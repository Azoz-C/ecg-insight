"""Software-only fixtures for acquisition and cohort preparation; no expert labels."""

from itertools import pairwise
from types import SimpleNamespace

import numpy as np
import pytest

from research.step8.contracts import GateError, qualify, write_new
from research.step8.ltstdb_pilot import (
    RangeSource,
    allocation,
    checksum_map,
    decode_212,
    fetch,
    patient_id,
    select_windows,
    urd_intervals,
)


def test_allocation_groups_every_related_record_and_excludes_exposed():
    records = [f"s2{p:03d}1" for p in range(1, 81)] + ["s20272", "s20273", "s20274"]
    first = allocation(records, ["029", "056", "057", "060", "062", "076", "080"])
    assert first == allocation(list(reversed(records)), ["080", "076", "062", "060", "057", "056", "029"])
    for role in ("development_pilot", "calibration", "final"):
        assert len([r for r in first if r["role"] == role]) == 20
    repeated = next(r for r in first if r["patient_id"] == "027")
    assert len(repeated["records"]) == 4
    assert next(r for r in first if r["patient_id"] == "029")["role"] == "previously_exposed"
    assert patient_id("s30732") == "073"
    with pytest.raises(GateError):
        patient_id("s20271/../../x")


def test_publisher_checksums_and_exclusive_downloads(tmp_path, monkeypatch):
    import hashlib
    import io

    payload = b"original samples"
    checksum = hashlib.sha256(payload).hexdigest()
    assert checksum_map(checksum + " sample.dat")["sample.dat"] == checksum
    with pytest.raises(GateError, match="duplicate"):
        checksum_map((checksum + " sample.dat\n") * 2)
    monkeypatch.setattr("urllib.request.urlopen", lambda *a, **kw: io.BytesIO(payload))
    path = tmp_path / "source.dat"
    fetch(path, "https://example.invalid/test", checksum)
    fetch(path, "https://example.invalid/test", checksum)
    assert path.read_bytes() == payload
    with pytest.raises(GateError, match="existing_source_integrity"):
        fetch(path, "https://example.invalid/test", "0" * 64)
    with pytest.raises(GateError, match="download_checksum"):
        fetch(tmp_path / "bad.dat", "https://example.invalid/test", "0" * 64)
    assert not (tmp_path / "bad.dat").exists()


def test_urd_pairing_is_lead_specific_and_rejects_malformed_boundaries():
    ann = SimpleNamespace(
        sample=[10, 15, 30, 40], aux_note=["(urd0", "(urd1", "urd0)", "urd1)"], chan=[0, 1, 0, 1]
    )
    assert urd_intervals(ann, 0, 100) == [(10, 30)]
    assert urd_intervals(ann, 1, 100) == [(15, 40)]
    ann.aux_note[-1] = "missing"
    with pytest.raises(GateError, match="unclosed"):
        urd_intervals(ann, 1, 100)


def test_sampling_preserves_real_samples_and_reports_unavailable_strata():
    raw = np.random.default_rng(123).normal(size=100000)
    reader = lambda start, end: raw[start:end]
    rows, waves, gaps = select_windows(
        len(raw),
        10,
        [(1000, 4000), (9000, 14000), (80000, 83000)],
        [20000, 30000, 40000, 50000, 60000],
        reader,
        123,
    )
    assert len(rows) == 20
    assert (
        rows
        == select_windows(
            len(raw),
            10,
            [(1000, 4000), (9000, 14000), (80000, 83000)],
            [20000, 30000, 40000, 50000, 60000],
            reader,
            123,
        )[0]
    )
    ordered = sorted(rows, key=lambda r: r["start_sample"])
    assert all(a["end_sample"] <= b["start_sample"] for a, b in pairwise(ordered))
    for row in rows:
        assert np.array_equal(waves[row["start_sample"]], raw[row["start_sample"] : row["end_sample"]])
    rows, _, gaps = select_windows(len(raw), 10, [], [], reader, 123)
    assert len(rows) == 20
    assert {gap["stratum"] for gap in gaps} == {
        "source_urd_interior",
        "source_urd_boundary",
        "source_abnormal_beat",
    }
    assert sum(r["selection_stratum"] == "uniform_fallback" for r in rows) == 14


def test_reserved_patient_cannot_change_role_cohort_record_or_group(tmp_path, monkeypatch):
    path = tmp_path / "reservations.json"
    monkeypatch.setattr("research.step8.contracts.COHORT_RESERVATIONS", path)
    write_new(
        path,
        {
            "assignments": [
                {
                    "dataset": "LTSTDB",
                    "patient_id": "003",
                    "role": "development_pilot",
                    "cohort_id": "test-cohort",
                    "records": ["s20031"],
                    "patient_group": "LTSTDB:003",
                }
            ]
        },
    )
    row = {
        "dataset": "LTSTDB",
        "patient_id": "003",
        "role": "development_pilot",
        "cohort_id": "test-cohort",
        "recording_id": "s20031",
        "patient_group": "LTSTDB:003",
    }
    for key, value, reason in [
        ("role", "final", "role"),
        ("cohort_id", "another-study", "cohort"),
        ("recording_id", "fake", "record"),
        ("patient_group", "fake", "group"),
    ]:
        assert "reserved_patient_" + reason + "_mismatch" in qualify({**row, key: value}, ledger={})
    assert not any("reserved_patient" in r for r in qualify(row, ledger={}))


@pytest.mark.parametrize("channels", [2, 3])
def test_range_decoding_original_channel_order_missingness_and_wfdb_parity(tmp_path, monkeypatch, channels):
    import io

    digital = np.random.default_rng(99).integers(-2048, 2048, size=(5000, channels), dtype=np.int16)
    digital[42, 0] = -2048
    flat = digital.flatten().astype(np.int32) & 4095
    packed = np.empty((len(flat) // 2, 3), dtype=np.uint8)
    packed[:, 0] = flat[0::2] & 255
    packed[:, 1] = ((flat[0::2] >> 8) & 15) | ((flat[1::2] >> 4) & 240)
    packed[:, 2] = flat[1::2] & 255
    data = packed.tobytes()
    assert np.array_equal(decode_212(data), digital.flatten())

    class Response(io.BytesIO):
        status = 206

    def respond(request, timeout):
        left, right = map(int, request.get_header("Range").split("=")[1].split("-"))
        response = Response(data[left : right + 1])
        response.headers = {"Content-Range": f"bytes {left}-{right}/{len(data)}"}
        return response

    monkeypatch.setattr("urllib.request.urlopen", respond)
    header = SimpleNamespace(
        n_sig=channels,
        sig_len=5000,
        fs=250,
        baseline=[100] * channels,
        adc_gain=[200] * channels,
        sig_name=["ECG" + str(i) for i in range(channels)],
        units=["mV"] * channels,
    )
    source = RangeSource(tmp_path, "s20031", header, "a" * 64)
    # Odd starts on three-channel data exercise 12-bit pair/frame alignment.
    raw = source.read(3, 2503)
    expected = (digital[3:2503, 0].astype(float) - 100) / 200
    expected[digital[3:2503, 0] == -2048] = np.nan
    assert np.array_equal(raw, expected, equal_nan=True)
    source.verify_wfdb(3, 2503, raw)
    assert np.array_equal(raw, source.read(3, 2503), equal_nan=True)
    assert source.evidence[3]["full_dat_hash_verified"] is False
    (tmp_path / "s20031-3-2503.dat").write_bytes(b"corrupt")
    with pytest.raises(GateError, match="cached_range_integrity"):
        source.read(3, 2503)


def test_range_server_cannot_ignore_requested_boundaries(tmp_path, monkeypatch):
    import io

    class Response(io.BytesIO):
        status = 200

        def __init__(self, data):
            super().__init__(data)
            self.headers = {}

    monkeypatch.setattr("urllib.request.urlopen", lambda *a, **kw: Response(b"wrong full record"))
    header = SimpleNamespace(n_sig=2, sig_len=5000)
    source = RangeSource(tmp_path, "s20031", header, "a" * 64)
    with pytest.raises(GateError, match="server_range"):
        source.read(0, 2500)
