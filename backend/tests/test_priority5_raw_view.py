import hashlib
import io
from zipfile import ZipFile

import numpy as np
import pytest

from app.models import QualityConfig
from app.processing.validity import source_validity
from app.quality.evidence import assess_evidence
from app.quality.raw_view import MAX_CONTEXT_BYTES, load_raw_context


def archive(path, raw):
    np.savez_compressed(path, raw=raw, unrelated=np.arange(1000))


def test_partial_view_preserves_grid_context_and_archive(tmp_path, monkeypatch):
    path = tmp_path / "legacy.npz"
    raw = np.sin(np.arange(1_000_000) / 11)
    archive(path, raw)
    digest = hashlib.sha256(path.read_bytes()).digest()
    accessed = []
    original_open = ZipFile.open

    def tracked_open(self, name, *args, **kwargs):
        accessed.append(name.filename if hasattr(name, "filename") else name)
        return original_open(self, name, *args, **kwargs)

    monkeypatch.setattr(ZipFile, "open", tracked_open)
    monkeypatch.setattr(np, "load", lambda *a, **kw: pytest.fail("Full NPZ loading is forbidden here"))
    view = load_raw_context(path, 100, 400_250, 400_750)
    assert accessed == ["raw.npy"]
    assert len(view) == len(raw) and view._values.nbytes < MAX_CONTEXT_BYTES
    assert len(view._values) <= 1200
    np.testing.assert_array_equal(view[400_000:401_000], raw[400_000:401_000])
    with pytest.raises(ValueError, match="outside"):
        _ = view[0:10]
    assert hashlib.sha256(path.read_bytes()).digest() == digest
    validity = source_validity(raw, "Lead A")
    from_view = assess_evidence(view, 100, validity, QualityConfig(), "id", "revision", 400_250, 400_750)
    reference = assess_evidence(raw, 100, validity, QualityConfig(), "id", "revision", 400_250, 400_750)
    assert from_view == reference


@pytest.mark.parametrize("start,end", [(0, 1), (999, 1000), (1000, 1001), (1999, 2000), (0, None)])
def test_range_boundaries(tmp_path, start, end):
    path = tmp_path / "signal.npz"
    raw = np.arange(2000, dtype=np.float64)
    archive(path, raw)
    view = load_raw_context(path, 100, start, end)
    end = len(raw) if end is None else end
    np.testing.assert_array_equal(view[start:end], raw[start:end])


@pytest.mark.parametrize("start,end", [(-1, 1), (1, 1), (2, 1), (0, 2001)])
def test_invalid_ranges(tmp_path, start, end):
    path = tmp_path / "signal.npz"
    archive(path, np.arange(2000, dtype=float))
    with pytest.raises(ValueError, match="interval"):
        load_raw_context(path, 100, start, end)


@pytest.mark.parametrize("dtype", ["<i2", "<f4", ">f8"])
def test_numeric_storage_types_preserve_values(tmp_path, dtype):
    path = tmp_path / "signal.npz"
    raw = np.arange(2000, dtype=dtype)
    archive(path, raw)
    view = load_raw_context(path, 100, 1000, 1001)
    np.testing.assert_array_equal(view[1000:1001], raw[1000:1001])
    assert view.dtype == raw.dtype


def test_large_requested_context_is_rejected_before_sample_read(tmp_path):
    path = tmp_path / "long.npz"
    archive(path, np.zeros(2_200_000, dtype=np.float64))
    with pytest.raises(ValueError, match="smaller sample interval"):
        load_raw_context(path, 10_000, 0, None)


def test_long_recording_full_request_rejected_but_late_view_remains_available(tmp_path):
    path = tmp_path / "long-grid.npz"
    fs = 100
    raw = np.sin(np.arange(1_005_000) / 11)
    archive(path, raw)
    with pytest.raises(ValueError, match="1000 ten-second windows"):
        load_raw_context(path, fs, 0, None)
    start, end = 1_002_000, 1_002_501
    view = load_raw_context(path, fs, start, end)
    np.testing.assert_array_equal(view[start:end], raw[start:end])
    validity = source_validity(raw, "Lead A")
    expected = assess_evidence(raw, fs, validity, QualityConfig(), "id", "revision", start, end)
    actual = assess_evidence(view, fs, validity, QualityConfig(), "id", "revision", start, end)
    assert actual == expected


def test_malformed_and_unsupported_raw_members_are_rejected(tmp_path):
    path = tmp_path / "broken.npz"
    path.write_bytes(b"not an archive")
    with pytest.raises(ValueError, match="malformed"):
        load_raw_context(path, 100, 0, None)
    archive(path, np.array([object()], dtype=object))
    with pytest.raises(ValueError, match="real numeric"):
        load_raw_context(path, 100, 0, None)
    buffer = io.BytesIO()
    np.save(buffer, np.arange(100, dtype=float))
    with ZipFile(path, "w") as z:
        z.writestr("raw.npy", buffer.getvalue()[:-8])
    with pytest.raises(ValueError, match="length"):
        load_raw_context(path, 100, 0, None)


def test_evidence_api_does_not_load_all_npz_members(client, monkeypatch):
    from app import main

    record = client.post("/api/ecg/demo").json()
    monkeypatch.setattr(main, "read_arrays", lambda *args: pytest.fail("Full archive loading is forbidden"))
    response = client.get(
        f"/api/ecg/{record['id']}/quality/evidence", params={"start_sample": 250, "end_sample": 750}
    )
    assert response.status_code == 200, response.text
    assert response.json()["revision"] == record["analysis"]["revision"]
