"""Offline BUT QDB audit and compact ECG-only preparation; never downloads data.

ZIP members are streamed for integrity. Only complete consensus-labeled 10 s
windows are written to temporary WFDB records. No full ECG array is allocated.
"""

import csv
import hashlib
import io
import json
import re
import stat
import zipfile
from collections import Counter
from itertools import pairwise
from pathlib import Path, PurePosixPath

CHUNK_BYTES = 1024 * 1024


def sha256_file(path):
    digest = hashlib.sha256()
    with Path(path).open("rb") as source:
        while chunk := source.read(CHUNK_BYTES):
            digest.update(chunk)
    return digest.hexdigest()


def write_json_new(path, value):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("x", encoding="utf-8") as output:
        json.dump(value, output, indent=2, allow_nan=False)


def discover_archive(root):
    candidates = sorted(p for p in Path(root).rglob("*") if p.is_file() and ".zip" in p.name.lower())
    complete = [p for p in candidates if zipfile.is_zipfile(p)]
    if len(complete) != 1:
        raise ValueError(
            f"Expected exactly one readable local ZIP; found {complete}; candidates: {candidates}"
        )
    return complete[0]


def safe_members(archive):
    members = archive.infolist()
    if len(members) > 10000 or sum(m.file_size for m in members) > 10 * 1024**3:
        raise ValueError("Archive exceeds bounded BUT QDB inspection limits.")
    names = set()
    for m in members:
        path = PurePosixPath(m.filename.replace("\\", "/"))
        if path.is_absolute() or ".." in path.parts or ":" in m.filename:
            raise ValueError(f"Unsafe member path: {m.filename}")
        if stat.S_ISLNK(m.external_attr >> 16) or m.flag_bits & 1:
            raise ValueError("Encrypted members and symlinks are not accepted.")
        if m.filename in names:
            raise ValueError(f"Duplicate member: {m.filename}")
        names.add(m.filename)
    return members


def read_small(archive, name):
    if archive.getinfo(name).file_size > 2 * CHUNK_BYTES:
        raise ValueError(f"Unexpected oversized metadata: {name}")
    return archive.read(name)  # ZipFile verifies CRC at EOF.


def annotation_streams(data, sample_count):
    """Keep the first data row; blanks are padding, never a Class-0 label.

    The bundled ann_reader.m uses four independent triplets and MATLAB inclusive
    1-based endpoints. Convert to 0-based [start, end) without off-by-one loss.
    """
    rows = [r for r in csv.reader(io.StringIO(data.decode("utf-8-sig"))) if r]
    if not rows or any(len(row) != 12 for row in rows):
        raise ValueError("Expected headerless CSV with exactly 12 fields per nonempty row.")
    streams = []
    for column in (0, 3, 6, 9):
        intervals = []
        padding = False
        for row in rows:
            cells = row[column : column + 3]
            if not any(cells):
                padding = True
                continue
            if padding or not all(re.fullmatch(r"\d+", c) for c in cells):
                raise ValueError("Invalid annotation values or nontrailing blank triplet.")
            start, end, label = map(int, cells)
            if label not in (0, 1, 2, 3) or not 1 <= start <= end <= sample_count:
                raise ValueError("Out-of-bounds annotation or invalid native class.")
            if start - 1 != (intervals[-1][1] if intervals else 0):
                raise ValueError("Annotation overlap or gap; refusing to infer labels.")
            intervals.append((start - 1, end, label))
        if not intervals or intervals[-1][1] != sample_count:
            raise ValueError("Annotation stream does not cover the header sample count.")
        streams.append(intervals)
    return streams


def consensus_evidence(streams):
    """Audit fourth supplied stream against experts; never regenerate a target."""
    points = sorted({point for stream in streams for a, b, _ in stream for point in (a, b)})
    indices = [0] * 4
    disagreements = Counter()
    annotated = matched = 0
    for a, b in pairwise(points):
        labels = []
        for i, stream in enumerate(streams):
            while stream[indices[i]][1] <= a:
                indices[i] += 1
            labels.append(stream[indices[i]][2])
        if labels[3] != 0:
            annotated += b - a
            if sorted(labels[:3])[1] == labels[3]:
                matched += b - a
            else:
                disagreements[",".join(map(str, labels))] += b - a
    return {
        "annotated_samples": annotated,
        "matches_expert_ordinal_median_samples": matched,
        "agreement_fraction": matched / annotated if annotated else None,
        "disagreement_samples_by_expert1_expert2_expert3_supplied_consensus": dict(disagreements),
        "target_policy": "Use supplied fourth triplet verbatim, including discrepancies; no relabeling.",
    }


def merge_same_class(intervals):
    merged = []
    for a, b, c in intervals:
        if merged and merged[-1][1] == a and merged[-1][2] == c:
            merged[-1] = (merged[-1][0], b, c)
        else:
            merged.append((a, b, c))
    return merged


def complete_windows(intervals, width):
    """Fixed recording-origin grid. Discard every class boundary and class 0."""
    windows = []
    for start, end, label in merge_same_class(intervals):
        if label == 0:
            continue
        first = ((start + width - 1) // width) * width
        windows.extend((a, a + width, label) for a in range(first, end - width + 1, width))
    return windows


def inventory(archive_path):
    records = []
    with zipfile.ZipFile(archive_path) as archive:
        members = safe_members(archive)
        names = [m.filename for m in members]
        readers = [n for n in names if n.endswith("/ann_reader.m")]
        if len(readers) != 1:
            raise ValueError("Missing unique bundled annotation reader.")
        reader_bytes = read_small(archive, readers[0])
        reader = reader_bytes.decode().replace("\r", "")
        if not re.search(r"sl\s*=\s*\[1\s+4\s+7\s+10\]", reader):
            raise ValueError("Bundled reader does not verify the expected four-triplet schema.")
        if "TA(j,i):TA(j,i+1))=TA(j,i+2)" not in reader:
            raise ValueError("Cannot verify inclusive sample indexing from bundled reader.")
        root = readers[0].rsplit("/", 1)[0]
        checksum_bytes = read_small(archive, f"{root}/SHA256SUMS.txt")
        checksums = {}
        for line in checksum_bytes.decode().splitlines():
            if line.strip():
                digest, filename = line.split(maxsplit=1)
                checksums[filename.lstrip("*").removeprefix("./")] = digest
        expected = [n for n in read_small(archive, f"{root}/RECORDS").decode().split() if n.endswith("_ECG")]
        observed = [n.removeprefix(root + "/").removesuffix(".hea") for n in names if n.endswith("_ECG.hea")]
        if set(expected) != set(observed):
            raise ValueError("RECORDS manifest and ECG headers do not match.")
        for relative in sorted(expected):
            rid = relative.split("/")[0]
            if not re.fullmatch(r"\d{6}", rid) or relative != f"{rid}/{rid}_ECG":
                raise ValueError("Unexpected subject/record naming scheme.")
            prefix = f"{root}/{rid}/{rid}"
            hea_name, dat_name, ann_name = (
                prefix + suffix for suffix in ("_ECG.hea", "_ECG.dat", "_ANN.csv")
            )
            hea, ann = read_small(archive, hea_name), read_small(archive, ann_name)
            for name, data in ((hea_name, hea), (ann_name, ann)):
                if hashlib.sha256(data).hexdigest() != checksums[name.removeprefix(root + "/")]:
                    raise ValueError(f"Published SHA256 mismatch: {name}")
            header = hea.decode().splitlines()
            first, signal = header[0].split(), header[1].split()
            fs, sample_count = float(first[2]), int(first[3])
            if first[0] != f"{rid}_ECG" or first[1] != "1" or fs != 1000:
                raise ValueError("Expected single-lead 1000 Hz ECG.")
            if signal[0] != f"{rid}_ECG.dat" or signal[1] != "16":
                raise ValueError("Compact streaming currently requires ordinary WFDB format 16.")
            if archive.getinfo(dat_name).file_size != sample_count * 2:
                raise ValueError("ECG payload length does not match WFDB header.")
            streams = annotation_streams(ann, sample_count)
            evidence = consensus_evidence(streams)
            if evidence["agreement_fraction"] is None or evidence["agreement_fraction"] < 0.99:
                raise ValueError(
                    "Fourth stream does not corroborate three-expert consensus; manual schema review needed."
                )
            windows = complete_windows(streams[3], round(10 * fs))
            counts = Counter(c for _, _, c in windows)
            durations = Counter()
            for a, b, c in streams[3]:
                durations[c] += b - a
            records.append(
                {
                    "recording_id": rid,
                    "subject_id": rid[:3],
                    "sampling_rate": fs,
                    "sample_count": sample_count,
                    "header": header,
                    "dat_member": dat_name,
                    "expected_dat_sha256": checksums[dat_name.removeprefix(root + "/")],
                    "consensus_intervals": streams[3],
                    "windows": windows,
                    "annotation_rows": max(map(len, streams)),
                    "stream_interval_counts": list(map(len, streams)),
                    "consensus_evidence": evidence,
                    "class_samples": dict(durations),
                    "class_window_counts": {str(c): counts[c] for c in (1, 2, 3)},
                    "metadata_crc_and_sha256_verified": True,
                }
            )
        return records, {
            "dataset_source": "BUT_QDB",
            "archive": str(Path(archive_path).resolve()),
            "archive_bytes": Path(archive_path).stat().st_size,
            "archive_sha256": sha256_file(archive_path),
            "archive_entries": len(members),
            "recordings": len(records),
            "unique_subjects": len({r["subject_id"] for r in records}),
            "ecg_dat_files": sum(n.endswith("_ECG.dat") for n in names),
            "ecg_header_files": len(observed),
            "annotation_files": sum(n.endswith("_ANN.csv") for n in names),
            "all_annotation_files_readable": True,
            "sampling_rates": sorted({r["sampling_rate"] for r in records}),
            "consensus_columns_one_based": {"start_sample": 10, "end_sample": 11, "quality_class": 12},
            "expert_triplets_one_based": [[1, 2, 3], [4, 5, 6], [7, 8, 9]],
            "schema_evidence": {
                "reader_member": readers[0],
                "reader_sha256": hashlib.sha256(reader_bytes).hexdigest(),
                "reader_text": reader,
                "interpretation": "Reader verifies four independent inclusive start/end/class triplets. It does not name their roles. Fourth-stream consensus identity is corroborated by comparison with the first three experts on every annotated sample; stored discrepancies are retained.",
                "csv_header": False,
                "original_endpoints": "1-based inclusive",
                "output_endpoints": "0-based, end exclusive; times in seconds from recording origin",
            },
            "window_rule": "10-second nonoverlapping recording-origin grid; entire window must be one supplied consensus class 1/2/3; adjacent same-class intervals merged; class 0 and class boundaries excluded.",
            "accelerometer_used": False,
            "records": [
                {k: v for k, v in r.items() if k not in ("header", "windows", "consensus_intervals")}
                for r in records
            ],
        }


def pack_record(archive, record, scratch):
    """Stream and hash full ZIP payload, retaining only selected window bytes.

    DEFLATE cannot skip unannotated compressed bytes independently. Reading to EOF
    validates ZIP CRC and published SHA256; unselected decompressed bytes are
    immediately discarded, never parsed into an ECG array or written to disk.
    """
    rid = record["recording_id"]
    base = Path(scratch) / f"{rid}_packed"
    ranges = [(a * 2, b * 2) for a, b, _ in record["windows"]]
    index = offset = retained = 0
    digest = hashlib.sha256()
    with archive.open(record["dat_member"]) as source, base.with_suffix(".dat").open("xb") as target:
        while chunk := source.read(CHUNK_BYTES):
            digest.update(chunk)
            limit = offset + len(chunk)
            while index < len(ranges) and ranges[index][0] < limit:
                a, b = ranges[index]
                left, right = max(a, offset), min(b, limit)
                if right > left:
                    target.write(memoryview(chunk)[left - offset : right - offset])
                    retained += right - left
                if b <= limit:
                    index += 1
                else:
                    break
            offset = limit
    if digest.hexdigest() != record["expected_dat_sha256"]:
        raise ValueError(f"ECG SHA256 mismatch: {rid}")
    expected_bytes = len(ranges) * 10000 * 2
    if retained != expected_bytes or offset != record["sample_count"] * 2:
        raise ValueError("Incomplete compact ECG packing.")
    first = record["header"][0].split()
    first[0], first[3] = base.name, str(retained // 2)
    signal = record["header"][1].split()
    signal[0] = base.name + ".dat"
    # Original whole-record initial value/checksum no longer describe this subset.
    signal[5], signal[6] = "0", "0"
    base.with_suffix(".hea").write_text(" ".join(first) + "\n" + " ".join(signal) + "\n#ECG\n")
    return base, retained
