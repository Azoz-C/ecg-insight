"""Local-only, frozen ECGAssess validation. Run from backend with --phase audit/infer/analyze.

Never extracts archives or writes waveforms. Only step5-* reports are writable.
Published matrices are used unchanged; conflicting lead identities are excluded.
"""

import argparse
import hashlib
import io
import json
import re
import zipfile
from pathlib import Path
from xml.etree import ElementTree as ET

import numpy as np
import pandas as pd
from sklearn.metrics import average_precision_score, roc_auc_score

from app.models import QualityConfig
from app.quality.features import extract_features
from app.quality.inference import frozen_probabilities, research_model_state
from app.quality.spectral import spectral_features
from research.prepare_datasets import read_android_record
from research.step3_qdb_failure_analysis import (
    MODEL,
    REPORTS,
    ROOT,
    clean,
    digest,
    feature_space,
    manual_inference,
    read,
    require,
    stats,
)

PREFIX = "step5-ecgassess-"
ARCHIVE = ROOT / "backend/training5/ECGAssess-main.zip"
CACHE = MODEL.parent / "challenge2011-sqi-v2-research.features.csv"
SEED = 20260914
N_BOOT = 2000
NS = {
    "s": "http://schemas.openxmlformats.org/spreadsheetml/2006/main",
    "r": "http://schemas.openxmlformats.org/officeDocument/2006/relationships",
}


def output(name):
    return REPORTS / (PREFIX + name)


def write_json(name, data):
    with output(name).open("x", encoding="utf-8") as f:
        f.write(json.dumps(clean(data), indent=2, allow_nan=False) + "\n")


def write_csv(name, frame):
    frame.to_csv(output(name), index=False, mode="x", float_format="%.17g")


def csv(name):
    return pd.read_csv(output(name), dtype={"record_id": str}, float_precision="round_trip")


def protect(capture=False):
    target = output("preservation-before.json")
    if capture and not target.exists():
        expected = read(REPORTS / "step4-qdb-preservation-before.json")
        v4 = read(REPORTS / "step4-qdb-verification.json")
        expected.update(v4["audit_code_sha256"])
        expected.update({"backend/research/reports/" + k: v for k, v in v4["output_sha256"].items()})
        # Include verification itself, all earlier tests and every runtime/frontend source.
        for folder in (
            ROOT / "backend/app",
            ROOT / "backend/tests",
            ROOT / "frontend",
            ROOT / "backend/research/reports",
            ROOT / "backend/research",
        ):
            for p in folder.rglob("*"):
                if (
                    not p.is_file()
                    or any(
                        k in p.parts
                        for k in (
                            "__pycache__",
                            "node_modules",
                            ".next",
                            ".pytest_cache",
                            ".ruff_cache",
                            "datasets",
                        )
                    )
                    or p.name.startswith(("step5-", "step5_", "test_step5"))
                    or p.suffix == ".pyc"
                ):
                    continue
                key = p.relative_to(ROOT).as_posix()
                if key not in expected:
                    expected[key] = digest(p)
        expected[ARCHIVE.relative_to(ROOT).as_posix()] = digest(ARCHIVE)
        for p in (ROOT / "backend/training").iterdir():
            if p.is_file():
                expected[p.relative_to(ROOT).as_posix()] = digest(p)
        actual = {k: digest(ROOT / k) for k in expected}
        require(actual == expected, "STOP: historical frozen hash mismatch")
        write_json("preservation-before.json", actual)
    before = read(target)
    after = {k: digest(ROOT / k) for k in before}
    require(after == before, "STOP: protected hash changed")
    return after


def workbook_cells(payload):
    """Read Office XML in memory, retaining cached values and sheet identities."""
    with zipfile.ZipFile(io.BytesIO(payload)) as book:
        strings = []
        if "xl/sharedStrings.xml" in book.namelist():
            strings = ["".join(x.itertext()) for x in ET.fromstring(book.read("xl/sharedStrings.xml"))]
        rels = {
            x.attrib["Id"]: x.attrib["Target"] for x in ET.fromstring(book.read("xl/_rels/workbook.xml.rels"))
        }
        result = {}
        for sheet in ET.fromstring(book.read("xl/workbook.xml")).findall("s:sheets/s:sheet", NS):
            ref = rels[sheet.attrib["{" + NS["r"] + "}id"]]
            name = ref.lstrip("/") if ref.startswith("/") else "xl/" + ref
            cells = {}
            for cell in ET.fromstring(book.read(name)).findall(".//s:c", NS):
                value = cell.find("s:v", NS)
                value = value.text if value is not None else None
                if cell.attrib.get("t") == "s":
                    value = strings[int(value)]
                elif cell.attrib.get("t") == "inlineStr":
                    value = "".join(cell.find("s:is", NS).itertext())
                cells[cell.attrib["r"]] = value
            result[sheet.attrib["name"]] = cells
        return result


def parse_annotations(z):
    rows, checks = [], []
    base = "ECGAssess-main/"
    for published, split in (("Training", "development"), ("Testing", "evaluation")):
        book_name = base + f"Annotation/Annotation {published} Set.xlsx"
        sheets = workbook_cells(z.read(book_name))
        require(
            set(sheets) == {"Acceptable", "Unacceptable", "Usable Acceptable", "Usable Unacceptable"},
            "Unexpected annotation sheets: inspect before selecting truth",
        )
        for group, sheet_name in (("I", "Acceptable"), ("II", "Unacceptable")):
            folder = base + f"Lists/{published} Data Set/"
            matches = [
                n
                for n in z.namelist()
                if n.startswith(folder) and n.endswith(f"Group {group} recording names.txt")
            ]
            require(len(matches) == 1, "Names file ambiguous")
            ids = z.read(matches[0]).decode().split()
            require(len(ids) == len(set(ids)) and all(re.fullmatch(r"\d+", x) for x in ids), "Invalid IDs")
            ann_name = folder + f"Annotation {published} Set Group {group}.txt"
            matrix = np.loadtxt(io.BytesIO(z.read(ann_name)), dtype=float, ndmin=2)
            require(matrix.shape == (len(ids), 12), "Annotation/name shape mismatch")
            require(np.isin(matrix, [0, 1]).all(), "Unknown label: inspect before analysis")
            labeled, usable = sheets[sheet_name], sheets["Usable " + sheet_name]
            leads = [labeled[f"{chr(66 + j)}2"].removeprefix("Lead ") for j in range(12)]
            require(len(set(leads)) == 12, "Duplicate lead name")
            require(
                labeled["B1"] == "Classification of Leads; 1 = accepted, 0 = not accepted",
                "Unexpected workbook label definition",
            )
            for i, rid in enumerate(ids):
                require(labeled[f"A{i + 3}"] == f"ECG Signal {i + 1}", "Workbook row order mismatch")
                for j, lead in enumerate(leads):
                    original = int(labeled[f"{chr(66 + j)}{i + 3}"])
                    exported = int(usable[f"{chr(65 + j)}{i + 1}"])
                    require(exported == matrix[i, j] == 1 - original, "Workbook/list labels disagree")
                    rows.append(
                        {
                            "record_id": rid,
                            "split": split,
                            "published_split": published,
                            "source_group": group,
                            "annotation_row": i + 1,
                            "annotation_column": j + 1,
                            "annotation_lead_name": lead,
                            "human_unacceptable": exported,
                            "human_label": "unacceptable" if exported else "acceptable",
                            "label_source": ann_name,
                            "workbook_source": book_name,
                            "label_status": "published final matrix; adjudication undocumented",
                        }
                    )
            checks.append(
                {
                    "split": split,
                    "source_group": group,
                    "records": len(ids),
                    "leads": matrix.size,
                    "acceptable": int((matrix == 0).sum()),
                    "unacceptable": int(matrix.sum()),
                    "workbook_list_exact": True,
                    "original_encoding_inverted": True,
                    "annotation_lead_order": leads,
                    "names_file": matches[0],
                }
            )
    frame = pd.DataFrame(rows)
    require(not frame.duplicated(["record_id", "annotation_column"]).any(), "Split overlap or duplicate")
    return frame, checks


def source_inventory():
    """Find existing Android set-a, select one verified extraction, never extract again."""
    candidates = []
    for root in sorted((ROOT / "backend/research/datasets").glob("challenge2011-local*")):
        for folder in sorted(root.rglob("Android_set-a*")):
            if (folder / "raw").is_dir() and (folder / "xml").is_dir():
                candidates.append(folder)
    require(bool(candidates), "No existing set-a extraction")
    # Set-a is split across p0..p19. Select an entire existing extraction, not one shard.
    chosen = candidates[0].parent
    mapping = {}
    for p in chosen.glob("Android_set-a*/raw/ecg*.raw"):
        rid = p.stem.removeprefix("ecg")
        xml = p.parent.parent / "xml" / (p.stem + ".xml")
        require(rid not in mapping, "Ambiguous record ID")
        if xml.exists():
            mapping[rid] = (p, xml)
    return mapping, [str(p.relative_to(ROOT)) for p in candidates]


def identity_check(values, text_values, native_names, annotation_names):
    """Same-position equality cannot resolve conflicting named channel metadata."""
    require(text_values.shape == (len(values), values.shape[1] + 1), "Waveform shape mismatch")
    require(np.array_equal(text_values[:, 0], np.arange(len(values))), "Sample index mismatch")
    require(len(native_names) == len(set(native_names)), "Duplicate source lead names")
    result = []
    for j, name in enumerate(annotation_names):
        diff = np.max(np.abs(values[:, j] - text_values[:, j + 1]))
        match = diff == 0
        resolved = match and name == native_names[j]
        corr = (
            float(np.corrcoef(values[:, j], text_values[:, j + 1])[0, 1])
            if np.std(values[:, j]) and np.std(text_values[:, j + 1])
            else np.nan
        )
        result.append(
            {
                "channel_index": j,
                "lead_name": native_names[j],
                "identity_max_abs_difference": diff,
                "identity_correlation": corr,
                "numerical_identity": match,
                "mapping_status": "included" if resolved else "excluded",
                "exclusion_reason": ""
                if resolved
                else ("annotation/source lead-name conflict" if match else "waveform identity mismatch"),
            }
        )
    return result


def audit():
    protect(capture=True)
    records, candidates = source_inventory()
    mapping, headers, slide_audit = [], [], []
    with zipfile.ZipFile(ARCHIVE) as z:
        annotations, checks = parse_annotations(z)
        entries = [
            {
                "name": i.filename,
                "bytes": i.file_size,
                "compressed_bytes": i.compress_size,
                "crc32": f"{i.CRC:08x}",
            }
            for i in z.infolist()
        ]
        docs = {n: z.read(n).decode() for n in z.namelist() if n.lower().endswith(".md")}
        for n in z.namelist():
            if n.endswith(".pptx"):
                with zipfile.ZipFile(io.BytesIO(z.read(n))) as deck:
                    titles = []
                    slides = sorted(
                        [s for s in deck.namelist() if re.fullmatch(r"ppt/slides/slide\d+.xml", s)],
                        key=lambda s: int(re.search(r"slide(\d+)", s)[1]),
                    )
                    for s in slides:
                        titles.append(
                            " ".join(
                                x.text or ""
                                for x in ET.fromstring(deck.read(s)).iter()
                                if x.tag.endswith("}t")
                            )
                        )
                    slide_audit.append({"file": n, "slide_count": len(slides), "titles": titles})
        for rid, group in annotations.groupby("record_id", sort=True):
            group = group.sort_values("annotation_column")
            member = "ECGAssess-main/set-a/" + rid + ".txt"
            if rid not in records or member not in z.namelist():
                mapping.extend(
                    group.assign(mapping_status="excluded", exclusion_reason="missing source").to_dict(
                        "records"
                    )
                )
                continue
            raw_path, xml_path = records[rid]
            values, fs, names = read_android_record(raw_path, xml_path)
            text_values = np.loadtxt(io.BytesIO(z.read(member)), delimiter=",")
            identities = identity_check(values, text_values, names, group.annotation_lead_name.tolist())
            require(fs == 500 and len(values) == 5000, "Non-10s source: inspect runtime handling")
            require(np.isfinite(values).all(), "Nonfinite source")
            headers.append(
                {
                    "record_id": rid,
                    "xml_path": str(xml_path.relative_to(ROOT)),
                    "raw_path": str(raw_path.relative_to(ROOT)),
                    "raw_sha256": digest(raw_path),
                    "xml_sha256": digest(xml_path),
                    "raw_header": xml_path.read_text(),
                    "native_lead_order": names,
                    "sample_count": len(values),
                    "sampling_rate": fs,
                    "ecgassess_text_sha256": hashlib.sha256(z.read(member)).hexdigest(),
                }
            )
            for (_, row), ident in zip(group.iterrows(), identities, strict=True):
                j = ident["channel_index"]
                mapping.append(
                    row.to_dict()
                    | ident
                    | {
                        "source_raw": str(raw_path.relative_to(ROOT)),
                        "source_xml": str(xml_path.relative_to(ROOT)),
                        "ecgassess_waveform_member": member,
                        "sample_count": len(values),
                        "sampling_rate": fs,
                        "duration_seconds": len(values) / fs,
                        "units": "uV",
                        "unit_evidence": "ECGAssess README and plot axis; XML omits unit",
                        "waveform_numeric_sha256": hashlib.sha256(
                            values[:, j].astype("<f8").tobytes()
                        ).hexdigest(),
                    }
                )
    result = pd.DataFrame(mapping)
    write_csv("mapping.csv", result)
    write_json(
        "audit.json",
        {
            "archive": str(ARCHIVE.relative_to(ROOT)),
            "archive_sha256": digest(ARCHIVE),
            "archive_entries": entries,
            "annotation_checks": checks,
            "documentation": docs,
            "slides": slide_audit,
            "source_headers": headers,
            "existing_source_extractions": candidates,
            "selected_extraction": str(Path(candidates[0]).parent),
            "annotation_policy": "Published Lists matrix, cross-checked cell-for-cell against workbook Usable sheets and inverted labeled sheets. No majority rule.",
            "individual_annotators_available": False,
            "consensus_adjudication_documented": False,
            "inter_annotator_agreement": None,
            "label_definition_verified": "Lists/readme.md: 0 acceptable, 1 unacceptable; workbook: 1 accepted, 0 not accepted.",
            "qrs_visibility_wording_locally_available": False,
            "label_definition_limitation": "No explicit heartbeat-identifiability criterion found in the two READMEs, workbook strings or slide text. QRS-unusable interpretation is a proposed proxy, not locally verified equivalence.",
            "annotation_filter_status": "Undocumented. README says annotation used PowerPoint plots. No 8-20 Hz annotation-filter specification found. AlgorithmsV5 filtering belongs to toolbox processing, not evidence of annotation preprocessing.",
            "waveform_representation": "All labeled text columns compared numerically with existing original Android short[] source; no annotation filter applied to inference.",
            "patient_ids_available": False,
            "sampling_unit": "record-level clustered analysis",
            "unknown_labels": 0,
            "download_count": 0,
            "extracted_waveform_files": 0,
            "mapping_counts": result.groupby(["split", "mapping_status", "human_label"])
            .size()
            .rename("n")
            .reset_index()
            .to_dict("records"),
        },
    )
    print(result.groupby(["split", "mapping_status", "human_label"]).size().to_string(), flush=True)


def numeric_features(raw, fs, config):
    return {k: f.value if f.available else np.nan for k, f in extract_features(raw, fs, config).items()}


def infer():
    protect()
    model = read(MODEL)
    require(research_model_state("qdb") == model, "Frozen runtime model mismatch")
    config = QualityConfig(**model["metadata"]["quality_config"])
    mapping = csv("mapping.csv")
    included = mapping[mapping.mapping_status == "included"].copy()
    cached = pd.read_csv(CACHE, dtype={"label_record_id": str}, float_precision="round_trip")
    require(not cached.duplicated(["label_record_id", "lead"]).any(), "Duplicate cache key")
    cached = cached.set_index(["label_record_id", "lead"])
    features = model["feature_list"]
    # Label-free deterministic development check covering every included channel.
    dev = included[included.split == "development"]
    check_rows = dev.groupby("lead_name", sort=True).first().reset_index()
    errors = []
    for row in check_rows.itertuples():
        raw, fs, names = read_android_record(ROOT / row.source_raw, ROOT / row.source_xml)
        actual = numeric_features(raw[:, row.channel_index], fs, config)
        saved = cached.loc[(row.record_id, row.lead_name)]
        for feature in features:
            if feature == "powerline_ratio":
                continue
            a, b = actual[feature], saved[feature]
            error = (
                abs(a - b)
                if np.isfinite(a) and np.isfinite(b)
                else (0 if pd.isna(a) and pd.isna(b) else np.inf)
            )
            errors.append(
                {
                    "record_id": row.record_id,
                    "lead_name": row.lead_name,
                    "feature": feature,
                    "abs_error": error,
                }
            )
    use_cache = max(e["abs_error"] for e in errors) <= 1e-12
    print(f"SQI cache parity: {use_cache}; max error {max(e['abs_error'] for e in errors)}", flush=True)
    rows = []
    for i, (rid, group) in enumerate(included.groupby("record_id", sort=True)):
        first = group.iloc[0]
        raw, fs, names = read_android_record(ROOT / first.source_raw, ROOT / first.source_xml)
        for row in group.itertuples(index=False):
            require(names[row.channel_index] == row.lead_name, "Lead changed after mapping")
            signal = raw[:, row.channel_index]
            require(
                hashlib.sha256(signal.astype("<f8").tobytes()).hexdigest() == row.waveform_numeric_sha256,
                "Signal changed after identity verification",
            )
            if use_cache:
                saved = cached.loc[(rid, row.lead_name)]
                measured = {f: saved[f] for f in features}
                measured["powerline_ratio"] = spectral_features(signal, fs, config.powerline_frequency)[
                    "powerline_ratio"
                ].value
            else:
                measured = numeric_features(signal, fs, config)
            rows.append(
                row._asdict() | measured | {"window_start_seconds": 0, "window_end_seconds": len(signal) / fs}
            )
        if (i + 1) % 50 == 0:
            print(f"Frozen inference features: {i + 1} records", flush=True)
    frame = pd.DataFrame(rows)
    p = frozen_probabilities(model, frame.to_dict("records"))
    _, _, contributions, logits = feature_space(frame, model)
    scalar_errors = []
    for i, row in enumerate(frame.to_dict("records")):
        _, scalar_logits, scalar_p = manual_inference(row, model)
        scalar_errors.append(max(np.max(np.abs(scalar_p - p[i])), np.max(np.abs(scalar_logits - logits[i]))))
    require(max(scalar_errors) < 1e-10, "Exact contribution/inference parity failure")
    for c in range(3):
        frame[f"p{c + 1}"] = p[:, c]
        frame[f"logit{c + 1}"] = logits[:, c]
    frame["qdb_class"] = p.argmax(axis=1) + 1
    frame["binary_c3_prediction"] = (frame.qdb_class == 3).astype(int)
    frame["margin23"] = logits[:, 1] - logits[:, 2]
    for j, name in enumerate(features + [f"{f}__missing" for f in features]):
        frame["contribution23__" + name] = contributions[:, 1, j] - contributions[:, 2, j]
    frame["intercept23"] = model["intercepts"][1] - model["intercepts"][2]
    write_csv("predictions.csv", frame)
    write_json(
        "inference-audit.json",
        {
            "sqi_cache_used": use_cache,
            "feature_cache": str(CACHE.relative_to(ROOT)),
            "feature_cache_sha256": digest(CACHE),
            "cache_check_rows": len(check_rows),
            "cache_checks": errors,
            "powerline_ratio_recomputed": True,
            "reason": "Cached mains frequency null; frozen QDB frequency 50 Hz. All other config fields identical.",
            "frozen_quality_config": config.model_dump(),
            "feature_count": len(frame),
            "maximum_manual_logit_or_probability_error": max(scalar_errors),
            "no_challenge2011_model_inference": True,
            "no_challenge2017_model_inference": True,
            "representation": "Original microvolt values from existing Android loader, native 500 Hz, complete 5000 samples. No resampling, extra filtering, scaling or cropping.",
        },
    )


def metrics(y, cls, score, weights=None):
    y, cls, score = np.asarray(y, int), np.asarray(cls, int), np.asarray(score, float)
    w = np.ones(len(y)) if weights is None else np.asarray(weights, float)
    positive = cls == 3
    tp, fn = w[(y == 1) & positive].sum(), w[(y == 1) & ~positive].sum()
    fp, tn = w[(y == 0) & positive].sum(), w[(y == 0) & ~positive].sum()
    div = lambda a, b: float(a / b) if b else np.nan
    sensitivity, specificity = div(tp, tp + fn), div(tn, tn + fp)
    both = (w[y == 0].sum() > 0) and (w[y == 1].sum() > 0)
    return {
        "tp": tp,
        "fn": fn,
        "fp": fp,
        "tn": tn,
        "sensitivity": sensitivity,
        "specificity": specificity,
        "ppv": div(tp, tp + fp),
        "npv": div(tn, tn + fn),
        "balanced_accuracy": (sensitivity + specificity) / 2,
        "f1": div(2 * tp, 2 * tp + fp + fn),
        "auroc": roc_auc_score(y, score, sample_weight=w) if both else np.nan,
        "auprc": average_precision_score(y, score, sample_weight=w) if both else np.nan,
    }


def cluster_weights(record_ids, draws):
    ids, inverse = np.unique(np.asarray(record_ids, str), return_inverse=True)
    return np.bincount(draws, minlength=len(ids))[inverse]


def cluster_bootstrap(frame, n=N_BOOT, seed=SEED):
    rng = np.random.default_rng(seed)
    n_records = frame.record_id.nunique()
    rows = []
    for i in range(n):
        draws = rng.integers(0, n_records, n_records)
        w = cluster_weights(frame.record_id, draws)
        result = metrics(frame.human_unacceptable, frame.qdb_class, frame.p3, w)
        rows.append(
            dict(
                resample=i,
                records_drawn=n_records,
                unique_records=len(set(draws)),
                lead_mass=int(w.sum()),
                **result,
            )
        )
    return pd.DataFrame(rows)


def cohorts(frame, count=20):
    rows = []
    for name, label, cls in (("A", 1, 2), ("B", 1, 3), ("C", 0, 3), ("D", 0, 1)):
        group = frame[
            (frame.split == "evaluation") & (frame.human_unacceptable == label) & (frame.qdb_class == cls)
        ].copy()
        group["selection_key"] = [
            hashlib.sha256(f"step5-v1|{r}|{l}".encode()).hexdigest()
            for r, l in zip(group.record_id, group.lead_name)
        ]
        rows.append(
            group.sort_values(["selection_key", "record_id", "lead_name"]).head(count).assign(cohort=name)
        )
    return pd.concat(rows, ignore_index=True)


def paired_records(frame, feature="p3"):
    rows = []
    for rid, group in frame.groupby("record_id", sort=True):
        a = group.loc[group.human_unacceptable == 0, feature].dropna()
        u = group.loc[group.human_unacceptable == 1, feature].dropna()
        if len(a) and len(u):
            rows.append(
                {
                    "record_id": rid,
                    "feature": feature,
                    "n_acceptable": len(a),
                    "n_unacceptable": len(u),
                    "median_acceptable": a.median(),
                    "median_unacceptable": u.median(),
                    "difference": u.median() - a.median(),
                }
            )
    return pd.DataFrame(rows)


def analyze():
    protect()
    frame = csv("predictions.csv")
    model = read(MODEL)
    evaluation = frame[frame.split == "evaluation"].copy()
    primary = metrics(evaluation.human_unacceptable, evaluation.qdb_class, evaluation.p3)
    boot = cluster_bootstrap(evaluation)
    write_csv("record-clustered-bootstrap.csv", boot)
    primary["clustered_95ci"] = {
        f: {
            "low": boot[f].quantile(0.025),
            "high": boot[f].quantile(0.975),
            "valid_resamples": int(boot[f].notna().sum()),
        }
        for f in ["sensitivity", "specificity", "balanced_accuracy", "auroc", "auprc"]
    }
    primary.update(
        n_leads=len(evaluation),
        n_records=evaluation.record_id.nunique(),
        n_acceptable=int((evaluation.human_unacceptable == 0).sum()),
        n_unacceptable=int(evaluation.human_unacceptable.sum()),
        seed=SEED,
        bootstrap_resamples=N_BOOT,
        bootstrap_unit="record ID",
        ci_method="percentile",
        auprc_definition="non-interpolated average precision",
        decision="frozen native argmax; positive iff Class 3",
        positive_reference="ECGAssess unacceptable: Class-3-like / QRS-unusable proxy",
        prevalence=evaluation.human_unacceptable.mean(),
    )
    breakdown = []
    for (split, label), g in frame.groupby(["split", "human_label"]):
        breakdown.append(
            dict(
                split=split,
                human_label=label,
                n=len(g),
                p3_summary=stats(g.p3),
                **{f"c{c}_n": int((g.qdb_class == c).sum()) for c in (1, 2, 3)},
                **{f"c{c}_fraction": (g.qdb_class == c).mean() for c in (1, 2, 3)},
            )
        )
    primary["three_class_breakdown"] = breakdown
    primary["development_descriptive"] = metrics(
        *[frame.loc[frame.split == "development", f] for f in ["human_unacceptable", "qdb_class", "p3"]]
    )
    lead_rows = []
    for lead, g in evaluation.groupby("lead_name", sort=True):
        u, a = g[g.human_unacceptable == 1], g[g.human_unacceptable == 0]
        row = dict(
            lead_name=lead,
            analysis_status="included",
            n_excluded=0,
            n_acceptable=len(a),
            n_unacceptable=len(u),
            median_unacceptable_p3=u.p3.median(),
            **metrics(g.human_unacceptable, g.qdb_class, g.p3),
        )
        for label, sub in (("all", g), ("acceptable", a), ("unacceptable", u)):
            row.update({f"{label}_c{c}_rate": (sub.qdb_class == c).mean() for c in (1, 2, 3)})
            row[f"{label}_baseline_median"] = sub.baseline_wander_ratio.median()
        lead_rows.append(row)
    excluded = csv("mapping.csv").query("split == 'evaluation' and mapping_status == 'excluded'")
    for lead, g in excluded.groupby("annotation_lead_name", sort=True):
        lead_rows.append(
            {
                "lead_name": lead,
                "analysis_status": "excluded: annotation/source name conflict",
                "n_acceptable": 0,
                "n_unacceptable": 0,
                "n_excluded": len(g),
                "n_excluded_acceptable": int((g.human_unacceptable == 0).sum()),
                "n_excluded_unacceptable": int(g.human_unacceptable.sum()),
            }
        )
    write_csv("per-lead.csv", pd.DataFrame(lead_rows))
    paired = paired_records(evaluation)
    write_csv("within-record.csv", paired)
    primary["within_record"] = {
        "n_records": len(paired),
        "higher": int((paired.difference > 0).sum()),
        "tied": int((paired.difference == 0).sum()),
        "fraction_higher": (paired.difference > 0).mean(),
        "difference": stats(paired.difference),
    }
    features = model["feature_list"]
    summaries, paired_features, discriminations = [], [], []
    for lead, scope in [("all", evaluation)] + list(evaluation.groupby("lead_name", sort=True)):
        for label, g in scope.groupby("human_label"):
            for feature in features:
                summaries.append(
                    dict(
                        lead_name=lead,
                        human_label=label,
                        feature=feature,
                        missing_n=int(g[feature].isna().sum()),
                        **stats(g[feature]),
                    )
                )
    for feature in features:
        pairs = paired_records(evaluation, feature)
        if len(pairs):
            rng = np.random.default_rng(SEED)
            values = pairs.difference.to_numpy()
            medians = np.median(values[rng.integers(0, len(values), (N_BOOT, len(values)))], axis=1)
            paired_features.append(
                dict(
                    feature=feature,
                    **stats(values),
                    fraction_lower=np.mean(values < 0),
                    bootstrap_median_low=np.quantile(medians, 0.025),
                    bootstrap_median_high=np.quantile(medians, 0.975),
                )
            )
        g = evaluation.dropna(subset=[feature])
        # Fixed raw direction, plus its complement for interpretation; never pick a cutoff.
        both = g.human_unacceptable.nunique() == 2
        discriminations.append(
            {
                "feature": feature,
                "finite_n": len(g),
                "missing_n": len(evaluation) - len(g),
                "high_value_auroc": roc_auc_score(g.human_unacceptable, g[feature]) if both else np.nan,
                "low_value_auroc": roc_auc_score(g.human_unacceptable, -g[feature]) if both else np.nan,
                "low_value_auprc": average_precision_score(g.human_unacceptable, -g[feature])
                if both
                else np.nan,
                "high_value_auprc": average_precision_score(g.human_unacceptable, g[feature])
                if both
                else np.nan,
            }
        )
    write_csv("feature-summary.csv", pd.DataFrame(summaries))
    write_csv("paired-feature-differences.csv", pd.DataFrame(paired_features))
    write_csv("feature-discrimination.csv", pd.DataFrame(discriminations))
    contribution_names = [c for c in frame if c.startswith("contribution23__")]
    errors = evaluation[(evaluation.human_unacceptable == 1) & (evaluation.qdb_class == 2)].copy()
    rankings = []
    for feature in contribution_names:
        v = errors[feature]
        rankings.append(
            dict(
                feature=feature.removeprefix("contribution23__"),
                **stats(v),
                mean=v.mean(),
                fraction_toward_c2=(v > 0).mean(),
                fraction_toward_c3=(v < 0).mean(),
            )
        )
    ranking = pd.DataFrame(rankings).sort_values("mean", ascending=False)
    write_csv("contribution-ranking.csv", ranking)

    def top(row, ascending):
        values = row[contribution_names].sort_values(ascending=ascending)
        values = values[values < 0] if ascending else values[values > 0]
        return json.dumps({k.removeprefix("contribution23__"): float(v) for k, v in values.head(5).items()})

    for g in (errors,):
        g["top_toward_c2"] = g.apply(lambda r: top(r, False), axis=1)
        g["top_toward_c3"] = g.apply(lambda r: top(r, True), axis=1)
    write_csv("logit-errors.csv", errors)
    selected = cohorts(evaluation)
    selected["top_toward_c2"] = selected.apply(lambda r: top(r, False), axis=1)
    selected["top_toward_c3"] = selected.apply(lambda r: top(r, True), axis=1)
    write_csv("error-cohorts.csv", selected)
    baseline = []
    for name, g in [("acceptable", evaluation[evaluation.human_unacceptable == 0])] + [
        (f"unacceptable_C{c}", evaluation[(evaluation.human_unacceptable == 1) & (evaluation.qdb_class == c)])
        for c in (3, 2, 1)
    ]:
        baseline.append(
            {
                "group": name,
                "n": len(g),
                "baseline_summary": stats(g.baseline_wander_ratio),
                "contribution23_summary": stats(g.contribution23__baseline_wander_ratio),
            }
        )
    primary["baseline_groups"] = baseline
    primary["error_cohort_counts"] = selected.groupby("cohort").size().to_dict()
    # Reuse the published Step-4 empirical weighted reference exactly, no native extraction.
    reference = pd.read_csv(
        REPORTS / "step4-qdb-subject-balanced-reference.csv", float_precision="round_trip"
    )
    comparisons = []
    for feature in features:
        human = evaluation.loc[evaluation.human_unacceptable == 1, feature]
        q = human.quantile([0.25, 0.5, 0.75]).to_numpy()
        comparisons.append(
            {
                "group": "ECGAssess unacceptable",
                "feature": feature,
                "weighting": "lead",
                "n": human.notna().sum(),
                "q25": q[0],
                "median": q[1],
                "q75": q[2],
            }
        )
        for r in reference[(reference.feature == feature)].itertuples():
            if r.exclude105 and r.native_class != 3:
                continue
            for weighting in ("window", "balanced"):
                comparisons.append(
                    {
                        "group": f"QDB Class {r.native_class}" + (" non-105" if r.exclude105 else ""),
                        "feature": feature,
                        "weighting": weighting,
                        "n": r.finite_windows,
                        "q25": getattr(r, weighting + "_q25"),
                        "median": getattr(r, weighting + "_median"),
                        "q75": getattr(r, weighting + "_q75"),
                        "subjects": r.subjects_with_finite_values,
                    }
                )
    write_csv("source-comparison.csv", pd.DataFrame(comparisons))
    write_json("primary-metrics.json", primary)
    print(json.dumps(clean(primary), indent=2), flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--phase", required=True, choices=["audit", "infer", "analyze"])
    args = parser.parse_args()
    {"audit": audit, "infer": infer, "analyze": analyze}[args.phase]()
