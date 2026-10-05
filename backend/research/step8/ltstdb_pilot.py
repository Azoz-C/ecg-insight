"""Prespecified new-patient LTSTDB pilot; acquisition does not create expert labels."""

import argparse
import hashlib
import re
import urllib.request
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime
from pathlib import Path

import numpy as np
import wfdb

from research.step8.contracts import ROOT, exposure_ledger, fingerprint, read_json, require, write_new
from research.step8.review import audit_bundle, build_packet, waveform_hash

BASE = "https://physionet.org/files/ltstdb/1.0.0/"
COHORT = "ltstdb-direct-qrs-pilot-20260916-v1"
RESERVATIONS = ROOT / "docs/step8/cohort-reservations.json"
SEED = 20260916
QUOTAS = {
    "uniform_time": 4,
    "source_urd_interior": 6,
    "source_urd_boundary": 4,
    "source_abnormal_beat": 4,
    "relative_low_amplitude": 2,
}


def digest(path):
    with Path(path).open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def patient_id(record):
    require(re.fullmatch(r"s[23][0-9]{3}[1-9]", record) is not None, "invalid_ltstdb_record_name")
    return record[2:5]


def checksum_map(text):
    result = {}
    for line in text.splitlines():
        checksum, name = line.split(maxsplit=1)
        require(re.fullmatch(r"[a-f0-9]{64}", checksum) is not None, "invalid_publisher_checksum")
        name = name.lstrip("*")
        require(name not in result, "duplicate_publisher_checksum")
        result[name] = checksum
    return result


def allocation(records, exposed):
    grouped = {}
    for record in records:
        grouped.setdefault(patient_id(record), []).append(record)
    available = sorted(set(grouped) - set(exposed))
    require(len(available) >= 60, "insufficient_unexposed_patients_for_roles")
    # Hash order is platform-stable and does not depend on labels or predictions.
    ordered = sorted(available, key=lambda p: fingerprint([SEED, p]))
    roles = {p: "previously_exposed" for p in exposed}
    for index, patient in enumerate(ordered):
        roles[patient] = (
            "development_pilot"
            if index < 20
            else "calibration"
            if index < 40
            else "final"
            if index < 60
            else "unallocated_reserve"
        )
    return [
        {
            "dataset": "LTSTDB",
            "patient_id": p,
            "patient_group": "LTSTDB:" + p,
            "records": sorted(grouped[p]),
            "role": roles[p],
            "cohort_id": COHORT,
        }
        for p in sorted(grouped)
    ]


def fetch(path, url, expected=None):
    """Retryable acquisition, exclusive final files; completed sources are never overwritten."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists():
        require(expected is not None and digest(path) == expected, "existing_source_integrity_failure")
        return
    partial = path.with_name(path.name + ".partial")
    with urllib.request.urlopen(url, timeout=60) as response, partial.open("wb") as out:
        while chunk := response.read(1024 * 1024):
            out.write(chunk)
    require(expected is None or digest(partial) == expected, "download_checksum_failure_" + path.name)
    partial.rename(path)


def reserve(destination):
    destination = Path(destination)
    require(not RESERVATIONS.exists() and not destination.exists(), "cohort_already_reserved")
    source = destination / "source"
    fetch(source / "RECORDS", BASE + "RECORDS")
    fetch(source / "SHA256SUMS.txt", BASE + "SHA256SUMS.txt")
    records = (source / "RECORDS").read_text().split()
    require(len(records) == len(set(records)) == 86, "unexpected_publisher_record_inventory")
    checksums = checksum_map((source / "SHA256SUMS.txt").read_text())
    require(digest(source / "RECORDS") == checksums["RECORDS"], "record_inventory_checksum_failure")
    assignments = allocation(records, exposure_ledger()["patients"]["LTSTDB"])
    result = {
        "version": 1,
        "cohort_id": COHORT,
        "seed": SEED,
        "dataset_version": "1.0.0",
        "created_at_utc": datetime.now(UTC).isoformat(),
        "publisher": BASE,
        "records_sha256": digest(source / "RECORDS"),
        "publisher_checksums_sha256": digest(source / "SHA256SUMS.txt"),
        "baseline_exposure_sha256": fingerprint(exposure_ledger()),
        "assignments": assignments,
        "scope": "Patient role reservation before downloading new waveforms or annotations. All related records and leads share the role.",
        "sampling": {
            "windows_per_patient": 20,
            "duration_seconds": 10,
            "quotas": QUOTAS,
            "low_amplitude_pool": 40,
            "fallback": "uniform nonoverlapping time; report missing strata",
            "record": "lexically first record per patient",
            "lead": "channel zero",
            "source_labels": "sampling evidence only; no assigned QRS readability labels",
        },
        "independent_domain": "20 final patients from a second acquisition domain still required",
    }
    write_new(RESERVATIONS, result)
    write_new(destination / "reservation.json", result)
    return result


def acquire(destination):
    destination = Path(destination)
    reservation = read_json(destination / "reservation.json")
    require(reservation == read_json(RESERVATIONS), "reservation_changed")
    source = destination / "source"
    require(
        digest(source / "SHA256SUMS.txt") == reservation["publisher_checksums_sha256"],
        "checksum_inventory_changed",
    )
    checksums = checksum_map((source / "SHA256SUMS.txt").read_text())
    records = [r["records"][0] for r in reservation["assignments"] if r["role"] == "development_pilot"]

    def download(record):
        for suffix in ("hea", "sta", "atr"):
            name = record + "." + suffix
            fetch(source / name, BASE + name, checksums[name])
        print("Verified development header and annotations " + record, flush=True)

    with ThreadPoolExecutor(max_workers=3) as executor:
        list(executor.map(download, records))
    return {
        "status": "development_metadata_verified",
        "patients": len(records),
        "waveforms": "Exact source byte ranges acquired during build; full DAT hashes are publisher references only.",
    }


def decode_212(data):
    require(len(data) % 3 == 0, "invalid_212_byte_count")
    blocks = np.frombuffer(data, dtype=np.uint8).reshape(-1, 3).astype(np.int16)
    values = np.empty(len(blocks) * 2, dtype=np.int16)
    values[0::2] = blocks[:, 0] | ((blocks[:, 1] & 15) << 8)
    values[1::2] = blocks[:, 2] | ((blocks[:, 1] >> 4) << 8)
    values[values >= 2048] -= 4096
    return values


class RangeSource:
    """Verified HTTP boundaries plus local content hashes; no full-file integrity claim."""

    def __init__(self, directory, record, header, publisher_hash):
        self.directory, self.record, self.header = Path(directory), record, header
        self.publisher_hash = publisher_hash
        self.directory.mkdir(parents=True, exist_ok=True)
        self.evidence = {}

    def read(self, start, end):
        h = self.header
        require(0 <= start < end <= h.sig_len, "range_outside_record")
        # Two complete frames preserve interleaved channel order for format 212.
        aligned_start, aligned_end = start - start % 2, end + end % 2
        require(aligned_end <= h.sig_len, "range_alignment_past_end")
        offset, stop = aligned_start * h.n_sig * 3 // 2, aligned_end * h.n_sig * 3 // 2
        total = (h.sig_len * h.n_sig * 3 + 1) // 2
        stem = f"{self.record}-{start}-{end}"
        path, meta_path = self.directory / (stem + ".dat"), self.directory / (stem + ".json")
        if path.exists():
            meta = read_json(meta_path)
            require(
                meta["sha256"] == digest(path)
                and meta["publisher_source_sha256"] == self.publisher_hash
                and meta["byte_start"] == offset
                and meta["byte_end_exclusive"] == stop,
                "cached_range_integrity_failure",
            )
            data = path.read_bytes()
        else:
            request = urllib.request.Request(
                BASE + self.record + ".dat", headers={"Range": f"bytes={offset}-{stop - 1}"}
            )
            with urllib.request.urlopen(request, timeout=30) as response:
                require(
                    response.status == 206
                    and response.headers.get("Content-Range") == f"bytes {offset}-{stop - 1}/{total}",
                    "server_range_or_timebase_mismatch",
                )
                data = response.read(stop - offset + 1)
                require(len(data) == stop - offset, "incomplete_source_range")
                meta = {
                    "recording_id": self.record,
                    "start_sample": start,
                    "end_sample": end,
                    "byte_start": offset,
                    "byte_end_exclusive": stop,
                    "record_bytes": total,
                    "publisher_source_sha256": self.publisher_hash,
                    "sha256": hashlib.sha256(data).hexdigest(),
                    "url": BASE + self.record + ".dat",
                    "etag": response.headers.get("ETag"),
                    "last_modified": response.headers.get("Last-Modified"),
                    "acquired_at_utc": datetime.now(UTC).isoformat(),
                    "full_dat_hash_verified": False,
                }
            with path.open("xb") as stream:
                stream.write(data)
            write_new(meta_path, meta)
        digital = decode_212(data).reshape(-1, h.n_sig)[start - aligned_start : end - aligned_start, 0]
        raw = (digital.astype(float) - h.baseline[0]) / h.adc_gain[0]
        raw[digital == -2048] = np.nan
        self.evidence[start] = meta
        return raw

    def verify_wfdb(self, start, end, raw):
        """Independent WFDB decoding of the same retained bytes and original calibration."""
        h = self.header
        aligned_start, aligned_end = start - start % 2, end + end % 2
        stem = f"{self.record}-{start}-{end}"
        header_path = self.directory / (stem + ".hea")
        content = f"{stem} {h.n_sig} {h.fs} {aligned_end - aligned_start}\n"
        for channel in range(h.n_sig):
            content += f"{stem}.dat 212 {h.adc_gain[channel]}({h.baseline[channel]})/{h.units[channel]} 12 0 0 0 0 {h.sig_name[channel]}\n"
        if not header_path.exists():
            header_path.write_text(content, encoding="ascii")
        else:
            require(header_path.read_text(encoding="ascii") == content, "range_header_changed")
        decoded = wfdb.rdrecord(str(self.directory / stem), channels=[0]).p_signal[:, 0]
        decoded = decoded[start - aligned_start : end - aligned_start]
        require(np.array_equal(decoded, raw, equal_nan=True), "wfdb_decoding_or_gain_parity_failure")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=["reserve", "acquire", "build"])
    parser.add_argument("--output", required=True)
    args = parser.parse_args()
    result = {"reserve": reserve, "acquire": acquire, "build": build}[args.action](args.output)
    print({"status": result.get("status", "prepared"), "output": args.output}, flush=True)


def urd_intervals(annotation, channel, length):
    """Pair this lead's published URD boundaries; never reinterpret them as QRS truth."""
    intervals, active = [], None
    for sample, note, chan in zip(annotation.sample, annotation.aux_note, annotation.chan):
        if int(chan) != channel:
            continue
        sample = int(sample)
        if note == f"(urd{channel}":
            require(active is None and 0 <= sample < length, "unpaired_urd_start")
            active = sample
        elif note == f"urd{channel})":
            require(active is not None and active < sample <= length, "unpaired_urd_end")
            intervals.append((active, sample))
            active = None
    require(active is None, "unclosed_urd_interval")
    return intervals


def select_windows(length, fs, urd, abnormal_samples, read_window, seed):
    """Nonoverlapping development sampling; shortages explicitly fall back to uniform time."""
    width = int(10 * fs)
    require(length >= 40 * width, "record_too_short_for_pilot_sampling")
    rng = np.random.default_rng(seed)
    selected, waves, deficits = [], {}, []
    hashes = set()

    def eligible(start):
        return 0 <= start <= length - width and all(
            start + width <= row["start_sample"] or start >= row["end_sample"] for row in selected
        )

    def add(start, stratum, fallback_for=None):
        start = int(start)
        if not eligible(start):
            return False
        raw = np.asarray(read_window(start, start + width), dtype=float)
        require(raw.shape == (width,), "source_window_length_mismatch")
        hashed = waveform_hash(raw)
        if hashed in hashes:
            return False
        row = {
            "start_sample": start,
            "end_sample": start + width,
            "selection_stratum": stratum,
            "fallback_for": fallback_for,
            "waveform_sha256": hashed,
        }
        selected.append(row)
        hashes.add(hashed)
        waves[start] = raw
        return True

    def choose(candidates, stratum, count):
        obtained = 0
        for start in rng.permutation(sorted(set(candidates))):
            if add(start, stratum):
                obtained += 1
                if obtained == count:
                    break
        if obtained < count:
            deficits.append({"stratum": stratum, "requested": count, "available_selected": obtained})

    uniform = rng.integers(0, length - width + 1, size=2000)
    choose(uniform, "uniform_time", QUOTAS["uniform_time"])
    interiors = [start for left, right in urd for start in range(left, right - width + 1, width)]
    choose(interiors, "source_urd_interior", QUOTAS["source_urd_interior"])
    boundaries = [int(edge - seconds * fs) for pair in urd for edge in pair for seconds in (2, 5, 8)]
    # Require an actual mixture of URD and non-URD time in the selected interval.
    boundaries = [
        start
        for start in boundaries
        if 0 < sum(max(0, min(start + width, b) - max(start, a)) for a, b in urd) < width
    ]
    choose(boundaries, "source_urd_boundary", QUOTAS["source_urd_boundary"])
    choose(
        [int(s) - width // 2 for s in abnormal_samples],
        "source_abnormal_beat",
        QUOTAS["source_abnormal_beat"],
    )
    pool = []
    pool_starts = rng.integers(0, length - width + 1, size=200)
    for start in pool_starts:
        start = int(start)
        if not eligible(start):
            continue
        raw = np.asarray(read_window(start, start + width), dtype=float)
        if np.all(np.isfinite(raw)) and np.ptp(raw) > 0:
            pool.append((float(np.ptp(raw)), start))
        if len(pool) == 40:
            break
    obtained = 0
    for amplitude, start in sorted(pool):
        if add(start, "relative_low_amplitude"):
            selected[-1]["peak_to_peak_mV"] = amplitude
            selected[-1]["amplitude_pool_size"] = len(pool)
            obtained += 1
        if obtained == QUOTAS["relative_low_amplitude"]:
            break
    if obtained < QUOTAS["relative_low_amplitude"]:
        deficits.append({"stratum": "relative_low_amplitude", "requested": 2, "available_selected": obtained})
    for deficit in deficits:
        for _ in range(deficit["requested"] - deficit["available_selected"]):
            for start in rng.integers(0, length - width + 1, size=2000):
                if add(start, "uniform_fallback", deficit["stratum"]):
                    break
            else:
                raise ValueError("insufficient_unique_nonoverlapping_windows")
    require(len(selected) == 20, "incorrect_patient_window_count")
    return selected, waves, deficits


def build(destination):
    destination = Path(destination)
    require(not (destination / "packet").exists(), "pilot_packet_already_built")
    reservation = read_json(destination / "reservation.json")
    require(reservation == read_json(RESERVATIONS), "reservation_changed")
    require(
        fingerprint(exposure_ledger()) == reservation["baseline_exposure_sha256"], "baseline_exposure_changed"
    )
    source = destination / "source"
    require(
        digest(source / "SHA256SUMS.txt") == reservation["publisher_checksums_sha256"],
        "checksum_inventory_changed",
    )
    checksums = checksum_map((source / "SHA256SUMS.txt").read_text())

    def prepare_patient(assignment):
        rows, all_waves, evidence = [], {}, []
        record, patient = assignment["records"][0], assignment["patient_id"]
        for suffix in ("hea", "sta", "atr"):
            name = record + "." + suffix
            require(digest(source / name) == checksums[name], "source_checksum_failure_" + name)
        path = str(source / record)
        header = wfdb.rdheader(path)
        require(
            header.fs == 250
            and header.n_sig in (2, 3)
            and set(header.units) == {"mV"}
            and set(header.fmt) == {"212"}
            and all(g > 0 for g in header.adc_gain)
            and header.sig_name[0],
            "unsupported_source_header",
        )
        quality = wfdb.rdann(path, "sta")
        beats = wfdb.rdann(path, "atr")
        urd = urd_intervals(quality, 0, header.sig_len)
        abnormal = [
            int(s)
            for s, symbol in zip(beats.sample, beats.symbol)
            if symbol in {"L", "R", "B", "A", "a", "J", "S", "V", "r", "F", "e", "j", "n", "E", "/", "f"}
        ]
        range_source = RangeSource(
            destination / "source-ranges" / record, record, header, checksums[record + ".dat"]
        )
        selected, waves, deficits = select_windows(
            header.sig_len, header.fs, urd, abnormal, range_source.read, SEED + int(patient)
        )
        # Independently decode all exported byte ranges with WFDB and original gain/baseline.
        for index, selected_row in enumerate(selected):
            start, end = selected_row["start_sample"], selected_row["end_sample"]
            range_source.verify_wfdb(start, end, waves[start])
            case = f"P{patient}-{index:02d}"
            all_waves[case] = waves[start]
            rows.append(
                {
                    **selected_row,
                    "case_id": case,
                    "dataset": "LTSTDB",
                    "patient_id": patient,
                    "patient_group": assignment["patient_group"],
                    "recording_id": record,
                    "lineage_id": "LTSTDB:" + patient,
                    "lead_id": header.sig_name[0],
                    "channel_index": 0,
                    "role": "development_pilot",
                    "cohort_id": COHORT,
                    "domain": "LTSTDB",
                    "patient_identity_verified": True,
                    "lineage_verified": True,
                    "lead_verified": True,
                    "alignment_verified": True,
                    "qualification_document": "docs/step8/pilot-qualification.md",
                    "qualification_evidence": "backend/research/step8-output/annotation-pilot-v1/qualification.json",
                    "units": "mV",
                    "sampling_rate": header.fs,
                    "source_sha256": checksums[record + ".dat"],
                    "source_hash_scope": "publisher_expected_full_DAT; acquired_ranges_hashed_locally",
                    "source_range_evidence": range_source.evidence[start],
                    "source_annotation_sha256": checksums[record + ".sta"],
                    "source_beat_annotation_sha256": checksums[record + ".atr"],
                    "target": "qrs_identifiable_throughout_interval",
                    "label_origin": "new_direct_expert_annotation",
                    "annotation_status": "awaiting_independent_review",
                    "previously_exposed": False,
                    "exposure_basis": "unexposed_at_prespecified_enrollment; development-exposed after preparation",
                    "selection": "difficulty_enriched_source_annotations_and_raw_amplitude; no model predictions",
                    "source_label": None,
                }
            )
        comments = "\n".join(header.comments)
        aliases = sorted(set(re.findall(r"\b(?:e[0-9]{4}|s[0-9]{5})\b", comments)))
        aliases = [a for a in aliases if a != record]
        evidence.append(
            {
                "patient_id": patient,
                "recording_id": record,
                "all_related_records": assignment["records"],
                "cross_database_source_aliases": aliases,
                "header_sha256": checksums[record + ".hea"],
                "source_sha256": checksums[record + ".dat"],
                "full_source_checksum_verified": False,
                "integrity_scope": "Published header/annotations fully verified; waveform byte boundaries and acquired-content hashes verified.",
                "sampling_rate": header.fs,
                "length_samples": header.sig_len,
                "lead": header.sig_name[0],
                "adc_gain_per_mV": header.adc_gain[0],
                "adc_baseline": header.baseline[0],
                "export_conversion_parity": True,
                "source_urd_intervals": [list(pair) for pair in urd],
                "strata": dict(Counter(r["selection_stratum"] for r in selected)),
                "sampling_shortfalls": deficits,
                "exposure": "development_only_from_acquisition_onward",
            }
        )
        print("Prepared 20 unlabeled windows from " + record, flush=True)
        return rows, all_waves, evidence

    rows, all_waves, evidence = [], {}, []
    assignments = [r for r in reservation["assignments"] if r["role"] == "development_pilot"]
    with ThreadPoolExecutor(max_workers=4) as executor:
        for patient_rows, patient_waves, patient_evidence in executor.map(prepare_patient, assignments):
            rows.extend(patient_rows)
            all_waves.update(patient_waves)
            evidence.extend(patient_evidence)
    require(len(rows) == 400 and len(evidence) == 20, "incomplete_pilot_cohort")
    require(len({r["waveform_sha256"] for r in rows}) == 400, "duplicate_waveform_across_patients")
    from research.step8.contracts import validate_manifest

    validate_manifest(rows, enforce_targets=True)
    qualification = {
        "status": "technically_qualified_awaiting_human_annotations",
        "cohort_id": COHORT,
        "reservation_sha256": fingerprint(reservation),
        "records": evidence,
        "qualified_windows": 400,
        "new_patients_at_enrollment": 20,
        "reviewer_responses": 0,
        "sampling_strata": dict(Counter(r["selection_stratum"] for r in rows)),
        "calibration_and_final_waveforms_accessed": False,
        "limitations": [
            "Source URD and beat labels are sampling cues, not reference QRS readability.",
            "Only required waveform byte ranges were acquired; publisher full-DAT hashes were not independently recomputed.",
            "Low amplitude is relative to 40 uniform candidates per patient, not a clinical threshold.",
            "Difficulty-enriched sample cannot estimate application prevalence.",
            "Physiological/artifact class support remains unknown until expert review.",
            "Patient identity is publisher-documented within LTSTDB; aliases must remain in the same role.",
        ],
    }
    write_new(destination / "qualification.json", qualification)
    write_new(destination / "case-rows.json", rows)
    with (destination / "source-windows.npz").open("xb") as stream:
        np.savez_compressed(stream, **all_waves)
    manifest = build_packet(rows, all_waves, destination / "packet", "new_patient")
    anonymous_waves = {r["case_id"]: all_waves[r["original_case_id"]] for r in manifest["cases"]}
    with (destination / "packet/custodian/raw-windows.npz").open("xb") as stream:
        np.savez_compressed(stream, **anonymous_waves)
    result = {
        "status": "pilot_ready_for_reviewer_assignment",
        "windows": 400,
        "patients": 20,
        "annotations": 0,
        "model_fitting_permitted": False,
        "packet_hash": manifest["packet_hash"],
        "blinding_audits": {slot: audit_bundle(destination / "packet" / slot) for slot in ("R1", "R2")},
    }
    write_new(destination / "readiness.json", result)
    return result


if __name__ == "__main__":
    main()
