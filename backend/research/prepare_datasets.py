"""Download official data or extract Challenge 2011 features. Run from backend.

uv run --group research python -m research.prepare_datasets download --dataset challenge2011 --root research/datasets
uv run --group research python -m research.prepare_datasets features --root research/datasets --output research/datasets/challenge_features.csv
"""

import argparse
import hashlib
import json
import os
import re
import shutil
import stat
import struct
import tempfile
import zipfile
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
from xml.etree import ElementTree

import httpx
import numpy as np
import pandas as pd
import wfdb

from app.models import QualityConfig
from app.quality.features import extract_features

MAX_ARCHIVE_FILES = 100_000
MAX_ARCHIVE_BYTES = 4 * 1024**3


def _safe_member_path(destination, name):
    """Resolve a ZIP member without allowing absolute paths or traversal."""
    normalized = name.replace("\\", "/")
    if normalized.startswith("/") or re.match(r"^[A-Za-z]:", normalized):
        raise ValueError(f"Unsafe absolute ZIP member: {name}")
    target = (destination / normalized).resolve()
    root = destination.resolve()
    if target != root and root not in target.parents:
        raise ValueError(f"Unsafe traversing ZIP member: {name}")
    return target


def safe_extract_zip(archive, destination):
    """Extract a local ZIP with path, symlink, count and expanded-size checks."""
    archive = Path(archive).resolve(strict=True)
    destination = Path(destination)
    with zipfile.ZipFile(archive) as source:
        members = source.infolist()
        if len(members) > MAX_ARCHIVE_FILES:
            raise ValueError(f"Archive has too many entries ({len(members):,}).")
        expanded = sum(item.file_size for item in members)
        if expanded > MAX_ARCHIVE_BYTES:
            raise ValueError(f"Archive expands beyond the {MAX_ARCHIVE_BYTES:,}-byte safety limit.")
        roots = {
            item.filename.replace("\\", "/").strip("/").split("/", 1)[0]
            for item in members
            if item.filename.strip("/")
        }
        shared_root = next(iter(roots)) if len(roots) == 1 else None
        for item in members:
            # Validate the original member before any shared-root rewrite. A
            # malicious leading ".." must never be mistaken for a wrapper.
            _safe_member_path(destination, item.filename)

        def extracted_name(item):
            normalized = item.filename.replace("\\", "/").strip("/")
            if shared_root and normalized == shared_root:
                return ""
            if shared_root and normalized.startswith(shared_root + "/"):
                return normalized[len(shared_root) + 1 :]
            return normalized

        for item in members:
            mode = item.external_attr >> 16
            if stat.S_ISLNK(mode):
                raise ValueError(f"Symbolic links are not accepted in dataset ZIPs: {item.filename}")
            _safe_member_path(destination, extracted_name(item))
        destination.mkdir(parents=True, exist_ok=True)
        for item in members:
            name = extracted_name(item)
            if not name:
                continue
            target = _safe_member_path(destination, name)
            if item.is_dir():
                target.mkdir(parents=True, exist_ok=True)
                continue
            target.parent.mkdir(parents=True, exist_ok=True)
            with source.open(item) as src, target.open("wb") as dst:
                shutil.copyfileobj(src, dst, length=1024 * 1024)
    return {
        "archive": str(archive),
        "entries": len(members),
        "expanded_bytes": expanded,
        "stripped_shared_root": shared_root,
    }


def _label_lists(folder):
    files = {path.name.lower(): path for path in folder.rglob("*") if path.is_file()}
    acceptable = files.get("records-acceptable")
    unacceptable = files.get("records-unacceptable")
    if acceptable and unacceptable and acceptable.parent == unacceptable.parent:
        return acceptable.parent, acceptable, unacceptable
    return None


def _wfdb_records(folder):
    return {path.stem for path in folder.glob("*.hea") if (folder / f"{path.stem}.dat").exists()}


def read_label_files(labels_dir):
    labels_dir = Path(labels_dir).resolve(strict=True)
    paths = {label: labels_dir / f"RECORDS-{label}.txt" for label in ("acceptable", "unacceptable")}
    missing = [str(path) for path in paths.values() if not path.is_file()]
    if missing:
        raise FileNotFoundError(f"Required label file(s) missing: {missing}")

    def parsed(path):
        values = path.read_text(encoding="utf-8-sig").split()
        if not values or any(not re.fullmatch(r"(?:ecg)?\d+", value) for value in values):
            raise ValueError(f"Invalid or empty recording-ID list: {path}")
        normalized = [value.removeprefix("ecg") for value in values]
        if len(normalized) != len(set(normalized)):
            raise ValueError(f"Duplicate recording IDs in {path}")
        return normalized

    result = {label: parsed(path) for label, path in paths.items()}
    overlap = set(result["acceptable"]) & set(result["unacceptable"])
    if overlap:
        raise ValueError(f"Recording IDs appear in both quality classes: {sorted(overlap)}")
    return result, {label: str(path) for label, path in paths.items()}


def _android_records(root):
    records = {}
    for raw in root.rglob("Android_set-a_p*/raw/ecg*.raw"):
        rid = raw.stem.removeprefix("ecg")
        xml = raw.parent.parent / "xml" / f"ecg{rid}.xml"
        if rid in records:
            raise ValueError(f"Duplicate Android Set A recording ID: {rid}")
        if not xml.is_file():
            raise ValueError(f"Missing XML metadata for Android Set A recording {rid}")
        records[rid] = {"raw": raw, "xml": xml}
    return records


def discover_challenge_set_a(root, labels_dir=None):
    """Find standard labeled Set A, and inventory unsupported Android Set A."""
    root = Path(root).resolve(strict=True)
    candidates = []
    for acceptable in root.rglob("RECORDS-acceptable"):
        found = _label_lists(acceptable.parent)
        if found:
            folder, good, bad = found
            good_ids = good.read_text(encoding="utf-8").split()
            bad_ids = bad.read_text(encoding="utf-8").split()
            available = _wfdb_records(folder)
            referenced = set(good_ids) | set(bad_ids)
            candidates.append(
                {
                    "folder": folder,
                    "acceptable": good_ids,
                    "unacceptable": bad_ids,
                    "available_records": available,
                    "missing_records": sorted(referenced - available),
                }
            )
    complete = [item for item in candidates if not item["missing_records"]]
    if complete:
        result = max(complete, key=lambda item: len(item["available_records"]))
        result["format"] = "wfdb"
        return result, {}

    android = _android_records(root)
    android_xml = list(root.rglob("Android_set-a_p*/xml/*.xml"))
    inventory = {
        "android_set_a_records": len(android),
        "android_raw_files": len(android),
        "android_xml_files": len(android_xml),
        "expected_leads": 12 if android else 0,
        "labeled_standard_candidates": len(candidates),
    }
    if labels_dir and android:
        labels, label_paths = read_label_files(labels_dir)
        labeled = set(labels["acceptable"]) | set(labels["unacceptable"])
        available = set(android)
        audit = {
            "acceptable_ids": len(labels["acceptable"]),
            "unacceptable_ids": len(labels["unacceptable"]),
            "total_labeled_ids": len(labeled),
            "dataset_recordings": len(available),
            "matching_ids": len(labeled & available),
            "unmatched_label_ids": sorted(labeled - available),
            "unlabeled_dataset_recordings": sorted(available - labeled),
            "label_files": label_paths,
        }
        inventory["label_audit"] = audit
        if audit["unmatched_label_ids"]:
            return None, inventory
        return {
            "format": "android_java_short_array",
            "records": android,
            "acceptable": labels["acceptable"],
            "unacceptable": labels["unacceptable"],
            "label_files": label_paths,
            "label_audit": audit,
        }, inventory
    return None, inventory


def extract_local_challenge_zip(archive, root):
    """Safely extract an outer PhysioNet snapshot and its Set A nested ZIP."""
    root = Path(root)
    archive = Path(archive).resolve(strict=True)
    source_hash = hashlib.sha256(archive.read_bytes()).hexdigest()
    final = root / "challenge2011-local"
    if final.exists():
        manifest_path = final / "local-zip-manifest.json"
        if not manifest_path.exists():
            raise ValueError("Existing extraction has no verification manifest; choose an empty root.")
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        if manifest.get("source_sha256") != source_hash:
            raise ValueError("Existing extraction belongs to a different ZIP.")
        return final, manifest
    root.mkdir(parents=True, exist_ok=True)
    staging = Path(tempfile.mkdtemp(prefix="challenge2011-local-", dir=root))
    try:
        outer = staging / "outer"
        outer_info = safe_extract_zip(archive, outer)
        nested = sorted(
            path
            for path in outer.rglob("*.zip")
            if "set-a" in path.name.lower() or "set_a" in path.name.lower()
        )
        nested_info = []
        for index, nested_zip in enumerate(nested):
            target = staging / "nested" / f"{index:02d}-{nested_zip.stem}"
            nested_info.append(
                {**safe_extract_zip(nested_zip, target), "destination": str(target.relative_to(staging))}
            )
        dataset, inventory = discover_challenge_set_a(staging)
        manifest = {
            "dataset_source": str(archive),
            "source_sha256": source_hash,
            "outer": outer_info,
            "nested_archives": nested_info,
            "standard_labeled_set_a_found": dataset is not None,
            "inventory": inventory,
        }
        (staging / "local-zip-manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
        staging.replace(final)
        return final, manifest
    except Exception:
        shutil.rmtree(staging, ignore_errors=True)
        raise


def fetch(base, name, destination):
    if not re.fullmatch(r"[A-Za-z0-9_.-]+", name):
        raise ValueError("Invalid dataset filename.")
    destination.mkdir(parents=True, exist_ok=True)
    target = destination / name
    if not target.exists():
        with httpx.stream("GET", base + name, follow_redirects=True, timeout=90) as response:
            response.raise_for_status()
            temporary = target.with_suffix(target.suffix + ".partial")
            with temporary.open("wb") as f:
                for chunk in response.iter_bytes():
                    f.write(chunk)
            temporary.replace(target)
    return {"file": name, "url": base + name, "sha256": hashlib.sha256(target.read_bytes()).hexdigest()}


def download(dataset, root):
    manifest = []
    if dataset == "challenge2011":
        base = "https://physionet.org/files/challenge-2011/1.0.0/set-a/"
        target = root / "challenge2011" / "set-a"
        ids = []
        for label in ("acceptable", "unacceptable"):
            name = f"RECORDS-{label}"
            manifest.append(fetch(base, name, target))
            ids.extend((target / name).read_text().split())
        for rid in sorted(set(ids)):
            for ext in ("hea", "dat"):
                manifest.append(fetch(base, f"{rid}.{ext}", target))
    else:
        # Noise sources plus official electrode-motion mixtures; arrhythmia 118/119 are clean references.
        for db, ids in (
            ("nstdb", ["bw", "ma", "em", "118e24", "118e06", "118e00", "118e_6"]),
            ("mitdb", ["118", "119"]),
        ):
            base = f"https://physionet.org/files/{db}/1.0.0/"
            target = root / db
            for rid in ids:
                for ext in ("hea", "dat", "atr") if db == "mitdb" else ("hea", "dat"):
                    manifest.append(fetch(base, f"{rid}.{ext}", target))
    (root / f"{dataset}-download-manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    print(f"Downloaded/verified {len(manifest)} files. Preserve PhysioNet attribution and dataset licenses.")


def read_android_record(raw_path, xml_path):
    """Decode Android Java-serialized short[] plus its nonclinical XML metadata."""
    metadata = ElementTree.parse(xml_path).getroot()
    fs = float(metadata.findtext("samplingfrequency"))
    leads = int(metadata.findtext("numberofleads"))
    names = [value.strip() for value in metadata.findtext("leadlabels").split(",")]
    if fs <= 0 or leads <= 0 or len(names) != leads:
        raise ValueError(f"Invalid ECG metadata: {xml_path}")
    serialized = Path(raw_path).read_bytes()
    if serialized[:6] != b"\xac\xed\x00\x05ur":
        raise ValueError(f"Unsupported Java serialization stream: {raw_path}")
    name_length = struct.unpack(">H", serialized[6:8])[0]
    offset = 8 + name_length + 8 + 1
    field_count = struct.unpack(">H", serialized[offset : offset + 2])[0]
    offset += 2
    if field_count != 0 or serialized[offset : offset + 2] != b"xp":
        raise ValueError(f"Expected a primitive Java short[]: {raw_path}")
    count = struct.unpack(">I", serialized[offset + 2 : offset + 6])[0]
    payload = serialized[offset + 6 :]
    if len(payload) != 2 * count or count % leads:
        raise ValueError(f"Java short[] length does not match {leads} leads: {raw_path}")
    values = np.frombuffer(payload, dtype=">i2").astype(float).reshape(-1, leads)
    return values, fs, names


def _android_feature_rows(task):
    rid, paths, quality_label, group_id, config_data, dataset_source = task
    values, fs, leads = read_android_record(paths["raw"], paths["xml"])
    config = QualityConfig.model_validate(config_data)
    rows = []
    for channel, lead in enumerate(leads):
        features = extract_features(values[:, channel], fs, config)
        rows.append(
            {
                "dataset_source": dataset_source,
                "record_id": f"ecg{rid}",
                "label_record_id": rid,
                "group_id": group_id,
                "lead": lead,
                "sampling_rate": fs,
                "label": 1 if quality_label == "acceptable" else 0,
                "quality_label": quality_label,
                "label_scope": "12_lead_record_inherited_by_lead",
                **{key: value.value for key, value in features.items()},
            }
        )
    return rows


def prepare_challenge(
    root, output, mains=None, subject_map=None, dataset_source=None, labels_dir=None, workers=None
):
    discovered, inventory = discover_challenge_set_a(root, labels_dir)
    if discovered is None:
        raise ValueError(
            "No complete labeled Challenge 2011 Set A was found. Required: RECORDS-acceptable, "
            "RECORDS-unacceptable, and matching ECG records. "
            f"Archive inventory: {json.dumps(inventory, sort_keys=True)}"
        )
    grouping = json.loads(subject_map.read_text()) if subject_map else {}
    examples = []
    config = QualityConfig(powerline_frequency=mains)
    seen = set()
    if discovered["format"] == "android_java_short_array":
        tasks = []
        for label in ("acceptable", "unacceptable"):
            for rid in discovered[label]:
                if rid in seen:
                    raise ValueError("Conflicting/duplicate record labels.")
                seen.add(rid)
                tasks.append(
                    (
                        rid,
                        discovered["records"][rid],
                        label,
                        str(grouping.get(rid, rid)),
                        config.model_dump(),
                        dataset_source or str(root),
                    )
                )
        worker_count = workers or min(8, os.cpu_count() or 1)
        with ProcessPoolExecutor(max_workers=worker_count) as executor:
            for index, rows in enumerate(executor.map(_android_feature_rows, tasks, chunksize=2), start=1):
                examples.extend(rows)
                if index % 50 == 0 or index == len(tasks):
                    print(
                        f"Extracted ECG SQI v2 features for {index}/{len(tasks)} labeled recordings.",
                        flush=True,
                    )
    else:
        folder = discovered["folder"]
        for label, value in (("acceptable", 1), ("unacceptable", 0)):
            ids = discovered[label]
            for rid in ids:
                if rid in seen:
                    raise ValueError("Conflicting/duplicate record labels.")
                seen.add(rid)
                record = wfdb.rdrecord(str(folder / rid))
                for channel, lead in enumerate(record.sig_name):
                    features = extract_features(record.p_signal[:, channel], record.fs, config)
                    examples.append(
                        {
                            "record_id": rid,
                            "group_id": str(grouping.get(rid, rid)),
                            "lead": lead,
                            "sampling_rate": float(record.fs),
                            "label": value,
                            "quality_label": label,
                            "dataset_source": dataset_source or str(folder),
                            "label_scope": "12_lead_record_inherited_by_lead",
                            **{key: feature_value.value for key, feature_value in features.items()},
                        }
                    )
    output.parent.mkdir(parents=True, exist_ok=True)
    pd.DataFrame(examples).to_csv(output, index=False)
    output.with_suffix(".metadata.json").write_text(
        json.dumps(
            {
                "dataset": "PhysioNet Challenge 2011 set-a v1.0.0",
                "dataset_source": dataset_source or str(folder),
                "quality_config": config.model_dump(),
                "feature_version": "ecg-sqi-v2.0",
                "records": len(seen),
                "leads": len(examples),
                "label_audit": discovered.get("label_audit"),
                "label_files": discovered.get("label_files"),
                "label_scope": "12_lead_record_inherited_by_lead",
                "subject_grouping": bool(subject_map),
                "limitation": "Unacceptable record labels do not prove every lead is unacceptable. Wearable single-lead quality is not validated by these proxy labels.",
            },
            indent=2,
        ),
        encoding="utf-8",
    )
    print(f"Prepared {len(examples)} lead examples from {len(seen)} records; grouped splitting is mandatory.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=["download", "extract-local", "features"])
    parser.add_argument("--dataset", choices=["challenge2011", "stress"], default="challenge2011")
    parser.add_argument("--root", type=Path, required=True)
    parser.add_argument("--output", type=Path)
    parser.add_argument("--mains", type=int, choices=[50, 60])
    parser.add_argument("--subject-map", type=Path)
    parser.add_argument("--zip", type=Path, dest="local_zip")
    parser.add_argument("--labels", type=Path)
    parser.add_argument("--workers", type=int, choices=range(1, 65))
    args = parser.parse_args()
    if args.action == "download":
        download(args.dataset, args.root)
    elif args.action == "extract-local":
        if not args.local_zip:
            parser.error("--zip is required for extract-local")
        extracted, manifest = extract_local_challenge_zip(args.local_zip, args.root)
        print(json.dumps({"extracted_to": str(extracted), **manifest}, indent=2))
    elif not args.output:
        parser.error("--output is required for features")
    else:
        prepare_challenge(
            args.root,
            args.output,
            args.mains,
            args.subject_map,
            str(args.local_zip) if args.local_zip else None,
            args.labels,
            args.workers,
        )


if __name__ == "__main__":
    main()
