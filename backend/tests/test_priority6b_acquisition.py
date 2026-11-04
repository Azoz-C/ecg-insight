"""Synthetic integrity and isolation-contract checks; no dataset or outcomes."""

import json
import zipfile

import pytest

from research.priority6b.acquisition import (
    LEADS,
    PREFIX,
    allocate,
    development_record_path,
    parse_checksums,
    read_verified_archive,
    sha256,
    stage,
)


def fixture_archive(path):
    files = {"RECORDS": b"data/1\ndata/2\ndata/3\ndata/4\ndata/5\n", "README": b"synthetic"}
    for ident in range(1, 6):
        for ext in ("hea", "dat", *LEADS):
            files[f"data/{ident}.{ext}"] = f"synthetic-{ident}-{ext}".encode()
    manifest = "".join(f"{sha256(data)} {name}\n" for name, data in sorted(files.items())).encode()
    with zipfile.ZipFile(path, "w") as z:
        for name, data in files.items():
            z.writestr(PREFIX + name, data)
        z.writestr(PREFIX + "SHA256SUMS.txt", manifest)
    return manifest


def test_checksum_parser_rejects_unsafe_and_duplicate_paths():
    digest = "a" * 64
    assert parse_checksums(f"{digest} README\n".encode()) == {"README": digest}
    for lines in (f"{digest} ../escape\n", f"{digest} a\n{digest} a\n", "invalid\n"):
        with pytest.raises(ValueError):
            parse_checksums(lines.encode())


def test_partition_is_reproducible_disjoint_and_validated():
    ids = [str(x) for x in range(1, 201)]
    dev, test = allocate(ids)
    assert (len(dev), len(test)) == (160, 40)
    assert (dev, test) == allocate(list(reversed(ids)))
    assert set(dev).isdisjoint(test)
    assert set(dev) | set(test) == set(ids)
    with pytest.raises(ValueError):
        allocate(["1", "1"])


def test_official_manifest_mismatch_fails_and_no_existing_stage_is_overwritten(tmp_path):
    archive = tmp_path / "test.zip"
    manifest = fixture_archive(archive)
    with pytest.raises(ValueError, match="manifest differ"):
        read_verified_archive(archive, (b"0" if manifest[:1] != b"0" else b"1") + manifest[1:])
    root = tmp_path / "staged"
    summary = stage(archive, root, manifest)
    assert summary["file_count"] == 72
    assert (summary["development_count"], summary["test_count"]) == (4, 1)
    with pytest.raises(FileExistsError):
        stage(archive, root, manifest)
    development = json.loads((root / "development/manifest.json").read_text())["record_ids"]
    custodian = json.loads((root / "custody/partition-manifest.json").read_text())
    assert development_record_path(root, development[0]).parent == root / "development/data"
    with pytest.raises(PermissionError):
        development_record_path(root, custodian["test"][0])
    with pytest.raises(PermissionError):
        development_record_path(root, "../../custody")
    log = (root / "logs/developer.jsonl").read_text().splitlines()
    assert [json.loads(line)["event"] for line in log] == [
        "development_access_allowed", "development_access_denied", "development_access_denied"
    ]


def test_archive_bad_content_checksum_is_rejected(tmp_path):
    archive = tmp_path / "test.zip"
    manifest = fixture_archive(archive)
    with zipfile.ZipFile(archive) as z:
        contents = {name: z.read(name) for name in z.namelist()}
    contents[PREFIX + "README"] = b"corrupt"
    with zipfile.ZipFile(archive, "w") as z:
        for name, value in contents.items():
            z.writestr(name, value)
    with pytest.raises(ValueError, match="checksum failures"):
        read_verified_archive(archive, manifest)
