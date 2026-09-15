"""Step-6 specification evidence only: cached tables, Office metadata, and integrity.

Run from repository root with the existing backend Python: --phase build or verify.
No application/research inference imports, waveform decoding, fitting, or threshold search.
New outputs use exclusive creation; existing reports are never overwritten.
"""

import argparse
import csv
import hashlib
import io
import json
import re
import zipfile
from pathlib import Path
from xml.etree import ElementTree as ET

import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
REPORTS = ROOT / "backend/research/reports"
MODELS = ROOT / "backend/research/models"


def read(name):
    return json.loads((REPORTS / name).read_text(encoding="utf-8"))


def frame(name):
    return pd.read_csv(REPORTS / name, dtype={"record_id": str}, float_precision="round_trip")


def digest(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def output(name, data):
    assert name.startswith("step6-")
    with (REPORTS / name).open("x", encoding="utf-8", newline="") as f:
        if name.endswith(".json"):
            json.dump(data, f, indent=2, ensure_ascii=False, allow_nan=False)
            f.write("\n")
        else:
            writer = csv.DictWriter(f, fieldnames=list(data[0]))
            writer.writeheader()
            writer.writerows(data)


def table(name, columns, rows):
    output(name, [dict(zip(columns, row, strict=True)) for row in rows])


def office_evidence(archive):
    """Small XML/text reads only; no media or waveform extraction."""
    result = {"readmes": {}, "code": {}, "workbooks": {}, "presentations": {}}
    ns = {"s": "http://schemas.openxmlformats.org/spreadsheetml/2006/main"}
    for member in archive.namelist():
        if member.lower().endswith("readme.md"):
            result["readmes"][member] = archive.read(member).decode("utf-8-sig")
        elif member.endswith(".py"):
            payload = archive.read(member)
            lines = payload.decode("utf-8-sig").splitlines()
            hits = [
                {"line": i + 1, "text": line}
                for i, line in enumerate(lines)
                if re.search(
                    r"aVR|aVF|annotat|adjudicat|reviewer|filter|plot|stationary_signal", line, re.IGNORECASE
                )
            ]
            result["code"][member] = {"sha256": hashlib.sha256(payload).hexdigest(), "matches": hits}
        elif member.endswith(".xlsx"):
            with zipfile.ZipFile(io.BytesIO(archive.read(member))) as book:
                shared = []
                if "xl/sharedStrings.xml" in book.namelist():
                    shared = ["".join(x.itertext()) for x in ET.fromstring(book.read("xl/sharedStrings.xml"))]
                sheets = [
                    x.attrib["name"]
                    for x in ET.fromstring(book.read("xl/workbook.xml")).findall("s:sheets/s:sheet", ns)
                ]
                lead_cells = []
                for part in book.namelist():
                    if re.fullmatch(r"xl/worksheets/sheet\d+.xml", part):
                        for cell in ET.fromstring(book.read(part)).findall(".//s:c", ns):
                            value = cell.find("s:v", ns)
                            value = value.text if value is not None else None
                            if cell.attrib.get("t") == "s" and value is not None:
                                value = shared[int(value)]
                            if value and (value in ["aVR", "aVF"] or "Classification" in value):
                                lead_cells.append({"part": part, "cell": cell.attrib["r"], "value": value})
                result["workbooks"][member] = {
                    "sheets": sheets,
                    "lead_cells": lead_cells,
                    "relevant_strings": [
                        s
                        for s in shared
                        if re.search(r"aVR|aVF|classif|annotat|review|QRS|filter", s, re.IGNORECASE)
                    ],
                }
        elif member.endswith(".pptx"):
            with zipfile.ZipFile(io.BytesIO(archive.read(member))) as deck:
                slides, notes, extra = [], [], []
                for part in deck.namelist():
                    if re.fullmatch(r"ppt/slides/slide\d+.xml", part):
                        slides.append(part)
                    if re.fullmatch(r"ppt/notesSlides/notesSlide\d+.xml", part):
                        notes.append(part)
                    if part in slides or part in notes:
                        texts = [
                            x.text
                            for x in ET.fromstring(deck.read(part)).iter()
                            if x.tag.endswith("}t") and x.text
                        ]
                        # Retain all non-title prose, including speaker notes, for a bounded protocol search.
                        prose = [t for t in texts if not re.fullmatch(r"\d+(_Recording_\d+)?|\d+_Figure", t)]
                        if prose:
                            extra.append({"part": part, "text": prose})
                result["presentations"][member] = {
                    "slide_count": len(slides),
                    "notes_slide_count": len(notes),
                    "non_title_text": extra,
                }
    return result


def counts_and_evidence():
    p = frame("step5-ecgassess-predictions.csv")
    m = frame("step5-ecgassess-mapping.csv")
    e = p[p.split == "evaluation"]
    bad = e[e.human_unacceptable == 1]
    flat = e[(e.flat_fraction == 1) & (e.longest_flat_duration_seconds == 10)]
    primary = read("step5-ecgassess-primary-metrics.json")
    assert len(p) == 4500 and len(e) == primary["n_leads"] == 3500
    assert e.record_id.nunique() == primary["n_records"] == 350
    assert len(bad) == primary["n_unacceptable"] == 1141
    assert len(e) - len(bad) == primary["n_acceptable"] == 2359
    assert bad.qdb_class.value_counts().to_dict() == {1: 867, 2: 146, 3: 128}
    assert len(flat) == 614 and flat.record_id.nunique() == 98
    assert flat.human_unacceptable.eq(1).all() and flat.qdb_class.eq(1).all()
    assert len(bad[bad.qdb_class.eq(1)]) - len(flat) == 253
    excluded = m[m.mapping_status == "excluded"]
    assert len(m) == 5400 and len(excluded) == 900
    assert set(excluded.annotation_column) == {4, 5}
    assert set(excluded.annotation_lead_name) == {"aVR", "aVF"}
    assert not p.annotation_column.isin([4, 5]).any()
    assert m.numerical_identity.all() and m.identity_max_abs_difference.eq(0).all()
    keys = ["record_id", "annotation_column", "human_unacceptable", "annotation_lead_name"]
    assert not m.duplicated(["record_id", "annotation_column"]).any()
    assert not p.duplicated(["record_id", "annotation_column"]).any()
    assert (
        p[keys]
        .sort_values(keys)
        .reset_index(drop=True)
        .equals(m[m.mapping_status.eq("included")][keys].sort_values(keys).reset_index(drop=True))
    )
    c = frame("step5-ecgassess-class1-contribution-ranking.csv")
    contribution = c[
        (c.group == "unacceptable_C1_fully_flat") & (c.feature == "longest_flat_duration_seconds")
    ].iloc[0]["median"]
    q = pd.read_csv(
        MODELS / "butqdb-sqi-v2-research.features.csv",
        dtype={"subject_id": str, "recording_id": str},
        float_precision="round_trip",
    )
    template_rows = []
    for population, data, grouping in [
        ("BUT_QDB_exposed", q, "quality_class"),
        ("ECGAssess_evaluation_exposed", e, "human_label"),
    ]:
        for label, part in [("all", data), *list(data.groupby(grouping))]:
            pair = part[["template_correlation_mean", "template_correlation_median"]].dropna()
            gap = pair.iloc[:, 0] - pair.iloc[:, 1]
            template_rows.append(
                {
                    "population": population,
                    "label": str(label),
                    "rows": len(part),
                    "finite_pairs": len(pair),
                    "missing_pairs": len(part) - len(pair),
                    "pearson": float(pair.corr().iloc[0, 1]),
                    "spearman": float(pair.corr(method="spearman").iloc[0, 1]),
                    "mean_minus_median_q25": float(gap.quantile(0.25)),
                    "mean_minus_median_median": float(gap.median()),
                    "mean_minus_median_q75": float(gap.quantile(0.75)),
                }
            )
    counts = {
        "saved_prediction_rows": len(p),
        "evaluation_leads": len(e),
        "evaluation_records": 350,
        "acceptable": 2359,
        "unacceptable": 1141,
        "unacceptable_c1": 867,
        "unacceptable_c2": 146,
        "unacceptable_c3": 128,
        "c3_sensitivity": 128 / 1141,
        "unacceptable_prediction_fractions": {str(k): v / 1141 for k, v in [(1, 867), (2, 146), (3, 128)]},
        "fully_flat_unacceptable_c1": 614,
        "fully_flat_records": 98,
        "nonflat_unacceptable_c1": 253,
        "excluded_leads": 900,
        "excluded_development": 200,
        "excluded_evaluation": 700,
        "flat_longest_run_c1_minus_c3_contribution": float(contribution),
        "inference_repeated": False,
        "labels_remapped": False,
        "constant_identification": "Reuse Step-5 flat_fraction=1 and longest duration=10 and supplemental waveform audit; no new waveform inference.",
    }
    return counts, p, m, q, template_rows


def lineage(mapping, archive, audit):
    feature_ids = set(
        pd.read_csv(
            MODELS / "challenge2011-sqi-v2-research.features.csv", usecols=["label_record_id"], dtype=str
        ).label_record_id
    )
    archive_ids = {
        Path(n).stem for n in archive.namelist() if re.fullmatch(r"ECGAssess-main/set-a/\d+\.txt", n)
    }
    source_xml = {
        p.stem.removeprefix("ecg"): p for p in (ROOT / audit["selected_extraction"]).rglob("ecg*.xml")
    }
    assert len(archive_ids) == 1000 and archive_ids <= set(source_xml)
    assert len(feature_ids) == 998 and feature_ids <= archive_ids
    annotated = set(mapping.record_id)
    assert len(annotated) == 450 and annotated <= feature_ids
    assert set(mapping[mapping.split.eq("development")].record_id).isdisjoint(
        mapping[mapping.split.eq("evaluation")].record_id
    )
    headers = {x["record_id"]: x for x in audit["source_headers"]}
    records = mapping.drop_duplicates("record_id").set_index("record_id")
    rows = []

    def add(parent, record, child, child_id, group, split, evidence, count, identity, path="", sha=""):
        rows.append(
            {
                "parent_population": parent,
                "parent_record_id": record,
                "child_population": child,
                "child_id": child_id,
                "canonical_group": group,
                "exposure_or_split": split,
                "evidence": evidence,
                "child_count": count,
                "identity_status": identity,
                "source_path": path,
                "source_sha256": sha,
            }
        )

    for rid in sorted(archive_ids):
        is_annotated = rid in annotated
        split = records.loc[rid, "split"] if is_annotated else "unannotated_in_final_matrices"
        add(
            "Challenge2011",
            rid,
            "ECGAssess",
            rid,
            "challenge2011:" + rid,
            split,
            "step5 mapping: all 12 numerical arrays equal by position; 4/5 name conflict"
            if is_annotated
            else "same record ID in source XML inventory and distributed set-a; not numerically rechecked in Step 6",
            12,
            "numerically_verified_all_12" if is_annotated else "record_id_lineage_only",
            str(source_xml[rid].relative_to(ROOT)),
            headers[rid]["raw_sha256"] if is_annotated else "",
        )
    qsplit = read("butqdb-split-audit.json")["partitions"]
    for split, values in qsplit.items():
        for rid in values["recordings"]:
            add(
                "BUT_QDB",
                rid,
                "native quality windows",
                rid,
                "butqdb:" + rid[:3],
                "exposed_original_" + split,
                "butqdb-split-audit.json",
                "all retained",
                "native consensus source",
            )
    noise = read("step2-noise-stress-dataset-audit.json")
    for s in noise["segments"]:
        add(
            "MIT_BIH",
            s["record_id"],
            "Step2_NSTDB_mixtures",
            s["segment_id"],
            "mitbih:" + s["subject_id"],
            "exposed_stress_only",
            "3 noise types x 6 SNRs; all nested native windows inherit parent group",
            18,
            "cached original-waveform SHA256",
            sha=s["original_waveform_sha256"],
        )
    for rid in ["118", "119"]:
        for suffix in ["24", "18", "12", "06", "00", "_6"]:
            add(
                "MIT_BIH",
                rid,
                "official_NSTDB",
                rid + "e" + suffix,
                "mitbih:" + rid,
                "exposed_stress_only",
                "retained nstdbgen and nstdb.doc: em derivatives of 118/119",
                1,
                "documented derivation; reference annotations copied from parent",
            )
    add(
        "NSTDB_noise",
        "bw;ma;em",
        "Step2_NSTDB_mixtures",
        "all mixtures",
        "noise_parent_and_excerpt",
        "exposed_stress_only",
        "step2 noise_excerpts retain channel/start/end; reuse across SNRs",
        2592,
        "shared noise and ECG parents; not independent replicates",
    )
    add(
        "Challenge2017",
        "8528 recordings",
        "severe_noise_warning",
        "frozen model",
        "waveform_hash_groups",
        "previously_developed_and_tested",
        "existing grouping amendment; patient identity unavailable",
        8528,
        "A00227=A01176; A02656=A03123 exact duplicate pairs",
    )
    overlap = {
        "ecgassess_distributed_record_ids": len(archive_ids),
        "challenge2011_cached_labeled_ids": len(feature_ids),
        "shared_annotated_record_ids": sorted(annotated),
        "shared_annotated_records": len(annotated),
        "shared_evaluation_records": records.split.eq("evaluation").sum().item(),
        "shared_development_records": records.split.eq("development").sum().item(),
        "distributed_without_original_record_label": sorted(archive_ids - feature_ids),
        "identity_limit": "450 annotated records numerically verified in Step 5; remaining 550 are ID/source lineage only. No new waveform checks.",
        "mitbih_subject_rule": "201 and 202 -> mitbih:201_202; IDs are namespaced by dataset",
        "all_challenge2011_ecgassess_forbidden_for_step7_fit_or_calibration": True,
    }
    return rows, overlap


def specifications():
    target_columns = [
        "stage",
        "question",
        "negative_or_available",
        "positive_or_invalid",
        "eligible_unit",
        "meaning",
        "allowed_labels",
        "excluded_labels",
        "qdb_relationship",
        "ecgassess_relationship",
        "challenge2017_relationship",
        "detector_f1_relationship",
    ]
    target_rows = [
        [
            "0",
            "Is sufficient signal information available to attempt ECG quality assessment?",
            "signal available for assessment",
            "signal-invalid / cannot evaluate",
            "raw single-lead segment with timebase and sample-validity metadata",
            "technical information validity; never cardiac diagnosis",
            "exact constant finite waveform or impossible input; future independently reviewed validity labels",
            "near-flat or rail heuristic alone; generic unacceptable/noisy labels",
            "none of C1/C2/C3 directly defines validity",
            "614 exact-flat cases support mathematical invalidity independent of acceptability label",
            "~ does not mean signal absent",
            "no mapping",
        ],
        [
            "A",
            "Are QRS complexes reliably identifiable throughout the segment?",
            "QRS usable",
            "QRS unreliable",
            "Stage-0 available; one lead; native 10 seconds; ambiguous/mixed-label windows excluded",
            "human technical ability to locate QRS consistently; no rhythm diagnosis or numeric detector cutoff",
            "QDB consensus C1/C2 -> usable; C3 -> unreliable; future target-specific reviewed labels",
            "QDB 0/unannotated; mixed consensus; Stage-0 invalid; unresolved leads; weak labels",
            "DIRECT within native QDB scope, transport unproven",
            "acceptable/unacceptable is potential PROXY only, not current training truth",
            "~ is WEAK PROXY only, recording-level rhythm task",
            "continuous auxiliary outcome, not truth",
        ],
        [
            "B",
            "Is detailed P-QRS-T morphology sufficiently interpretable?",
            "morphology usable",
            "morphology degraded while QRS remains identifiable",
            "Stage-0 available and reference QRS usable for training; predicted usable for deployment evaluation",
            "quality permits intended waveform/fiducial interpretation; absent physiological P waves or abnormal morphology alone is not artifact",
            "QDB consensus C1 -> usable; C2 -> degraded; future reviewed conditional morphology labels",
            "C3; invalid; QRS indeterminate; generic acceptable/unacceptable/rhythm labels",
            "DIRECT C1/C2 within native scope",
            "DO NOT MAP to detailed morphology",
            "DO NOT MAP",
            "QRS detector F1 cannot establish morphology quality",
        ],
    ]
    table("step6-target-definitions.csv", target_columns, target_rows)
    labels = [
        [
            "QDB C1",
            "UNUSABLE / DO NOT MAP",
            "inspect raw validity",
            "DIRECT",
            "usable",
            "DIRECT",
            "usable",
            "native consensus semantics only",
        ],
        [
            "QDB C2",
            "UNUSABLE / DO NOT MAP",
            "inspect raw validity",
            "DIRECT",
            "usable",
            "DIRECT",
            "degraded",
            "conditional on Stage-0 validity",
        ],
        [
            "QDB C3",
            "UNUSABLE / DO NOT MAP",
            "not necessarily no-signal",
            "DIRECT",
            "unreliable",
            "UNUSABLE / DO NOT MAP",
            "not applicable",
            "exclude invalid windows from Stage-A fitting, retain in end-to-end accounting",
        ],
        [
            "QDB 0 or mixed window",
            "UNUSABLE / DO NOT MAP",
            "inspect raw validity",
            "UNUSABLE / DO NOT MAP",
            "unknown",
            "UNUSABLE / DO NOT MAP",
            "unknown",
            "no automatic majority mapping",
        ],
        [
            "ECGAssess acceptable",
            "UNUSABLE / DO NOT MAP",
            "inspect raw validity",
            "PROXY",
            "potential usable",
            "UNUSABLE / DO NOT MAP",
            "unknown",
            "protocol provenance incomplete; validation only",
        ],
        [
            "ECGAssess unacceptable",
            "UNUSABLE / DO NOT MAP",
            "inspect raw validity",
            "PROXY",
            "potential unreliable",
            "UNUSABLE / DO NOT MAP",
            "unknown",
            "protocol provenance incomplete; validation only",
        ],
        [
            "ECGAssess columns 4/5",
            "UNUSABLE / DO NOT MAP",
            "raw-only checks possible without annotation",
            "UNUSABLE / DO NOT MAP",
            "excluded",
            "UNUSABLE / DO NOT MAP",
            "excluded",
            "unresolved provenance conflict; all future label-based use excluded",
        ],
        [
            "Exactly constant finite raw waveform",
            "DIRECT",
            "signal-invalid",
            "UNUSABLE / DO NOT MAP",
            "not assessed",
            "UNUSABLE / DO NOT MAP",
            "not assessed",
            "mathematical property, not a remapped source label",
        ],
        [
            "Challenge2017 ~",
            "UNUSABLE / DO NOT MAP",
            "not proof of no-signal",
            "WEAK PROXY",
            "possible unreliable",
            "UNUSABLE / DO NOT MAP",
            "unknown",
            "too noisy for rhythm task; not native window truth",
        ],
        [
            "Challenge2017 N/A/O",
            "UNUSABLE / DO NOT MAP",
            "inspect raw validity",
            "WEAK PROXY",
            "possible usable recording",
            "UNUSABLE / DO NOT MAP",
            "unknown",
            "do not label every window or infer clean morphology",
        ],
        [
            "Challenge2011 acceptable record",
            "UNUSABLE / DO NOT MAP",
            "inspect each lead",
            "WEAK PROXY",
            "record adequacy only",
            "UNUSABLE / DO NOT MAP",
            "unknown",
            "never inherit into all leads for Stage A/B",
        ],
        [
            "Challenge2011 unacceptable record",
            "UNUSABLE / DO NOT MAP",
            "inspect each lead",
            "WEAK PROXY",
            "record inadequacy only",
            "UNUSABLE / DO NOT MAP",
            "unknown",
            "some leads can remain usable",
        ],
        [
            "MIT-BIH beat annotation / detector F1",
            "UNUSABLE / DO NOT MAP",
            "inspect raw validity",
            "PROXY",
            "detector correctness outcome only",
            "UNUSABLE / DO NOT MAP",
            "unknown",
            "no F1 threshold defines expert QRS usability",
        ],
        [
            "NSTDB SNR including -6 dB",
            "UNUSABLE / DO NOT MAP",
            "not no-signal truth",
            "UNUSABLE / DO NOT MAP",
            "unknown",
            "UNUSABLE / DO NOT MAP",
            "unknown",
            "noise severity is experimental condition, not quality label",
        ],
    ]
    table(
        "step6-label-harmonization.csv",
        [
            "source_label",
            "stage0_mapping",
            "stage0_value",
            "stageA_mapping",
            "stageA_value",
            "stageB_mapping",
            "stageB_value",
            "restriction",
        ],
        labels,
    )
    roles = [
        [
            "BUT_QDB",
            "original train: 100;103;105;113;114;118;123;124;125",
            "YES",
            "YES",
            "raw mathematical validity only",
            "grouped development only",
            "group-disjoint calibration only; optional",
            "NO",
            "NO",
            "butqdb subject across all recordings",
            "C3 dominated by 105; native target only; already exposed",
        ],
        [
            "BUT_QDB",
            "original validation: 121;122;126",
            "NO",
            "NO",
            "known gate validation",
            "known validation; no model/threshold selection in primary plan",
            "NO",
            "NO",
            "NO",
            "butqdb subject",
            "already inspected; one C3 subject; preserve fit exclusion",
        ],
        [
            "BUT_QDB",
            "original test: 104;111;115",
            "NO",
            "NO",
            "known gate validation",
            "known source benchmark after model lock",
            "NO",
            "NO",
            "NO",
            "butqdb subject",
            "already inspected; one C3 subject; cannot become untouched again",
        ],
        [
            "ECGAssess",
            "published development 100 + evaluation 350 records; 10 unambiguous leads",
            "NO",
            "NO",
            "known flatline challenge cohort; not representative gate validation",
            "partial target validation / exposed external benchmark",
            "NO",
            "YES",
            "NO",
            "challenge2011 canonical record plus duplicates and all leads",
            "future training only after protocol/identity resolution AND formal role amendment; current evaluation remains fit-excluded",
        ],
        [
            "ECGAssess",
            "aVR/aVF columns 4/5: 900 leads",
            "NO",
            "NO",
            "raw unlabeled diagnostics only",
            "NO label-based evaluation",
            "NO",
            "NO label-based stress metrics",
            "NO",
            "challenge2011 canonical record",
            "unresolved provenance conflict",
        ],
        [
            "Challenge2011",
            "all local source records, including ECGAssess overlap",
            "NO",
            "NO",
            "raw validity diagnostics only",
            "historical recording-quality benchmark; not per-lead truth",
            "NO",
            "YES descriptive",
            "NO",
            "challenge2011 canonical record / duplicate components",
            "weak supervision deferred; ECGAssess shares source; recording-label inheritance forbidden",
        ],
        [
            "Challenge2017",
            "all local records and existing frozen noise model",
            "NO",
            "NO",
            "~ not Stage-0 truth",
            "secondary severe-noise warning benchmark",
            "NO for A/B",
            "YES",
            "NO certified untouched source",
            "waveform hash groups; patient identity unknown",
            "auxiliary Stage-A training deferred pending independent window labels; preserve authoritative v3 labels",
        ],
        [
            "MIT_BIH + NSTDB",
            "48 records / 47 subjects; all stress derivatives",
            "NO",
            "NO",
            "targeted engineering checks, not human validity truth",
            "reference-based detector degradation",
            "NO",
            "YES primary purpose",
            "NO already exposed",
            "mitbih subject; 201/202 together; ECG and noise parents",
            "no SNR or F1 conversion to quality labels",
        ],
        [
            "future independent source",
            "not yet acquired or reviewed; separate from development pilot",
            "NO",
            "NO",
            "YES final validity evaluation",
            "NO model-selection access",
            "NO",
            "possible prespecified final strata",
            "RESERVED POLICY; NOT AVAILABLE",
            "verified subject + recording + duplicate/derivative components",
            "seal inventory before model selection; no claimed final performance until available",
        ],
    ]
    table(
        "step6-dataset-roles.csv",
        [
            "dataset",
            "subset",
            "stageA_training",
            "stageB_training",
            "stage0_role",
            "validation",
            "calibration",
            "robustness",
            "final_holdout",
            "grouping",
            "restriction",
        ],
        roles,
    )
    features = [
        [
            "detector_agreement_sqi",
            "LIKELY MORE PORTABLE",
            "PRIMARY",
            "PRIMARY",
            "no deterministic rejection",
            "normalized amplitude and time matching aid transport; detector bandwidth, sample rate, lead/rhythm and shared errors still matter",
            "retain bounded [0,1] proxy + availability; no sign constraint or ground-truth claim",
        ],
        [
            "spectral_sqi",
            "UNKNOWN / MIXED",
            "PRIMARY",
            "PRIMARY",
            "zero power alone is insufficient outside exact constant case",
            "amplitude/polarity invariant ratio; acquisition passband, fs/Nyquist denominator, lead spectrum and additive noise change it",
            "retain with band metadata; version redesign if denominator support differs; no universal cutoff",
        ],
        [
            "baseline_wander_ratio",
            "LIKELY ACQUISITION-SENSITIVE",
            "EXCLUDE PRIMARY; descriptive audit",
            "PRIMARY descriptive predictor",
            "not a validity criterion",
            "DC detrending, low frequency response and denominator energy alter target direction; units cancel",
            "bounded [0,1]; no high=bad or low=C3 rule; transformations/ablation deferred",
        ],
        [
            "powerline_ratio",
            "LIKELY ACQUISITION-SENSITIVE",
            "DESCRIPTIVE / deferred",
            "DESCRIPTIVE / deferred",
            "not a rail or no-signal criterion",
            "mains 50/60, device notch/passband and Nyquist support; units cancel",
            "retain audit only with explicit mains/availability; no guessed frequency",
        ],
        [
            "skewness_sqi",
            "LIKELY ACQUISITION-SENSITIVE",
            "DESCRIPTIVE / deferred",
            "DESCRIPTIVE / deferred",
            "undefined on constant data",
            "sign flips with lead polarity; morphology and outliers change moments; translation/positive scale invariant",
            "exclude initial small baseline; no pathology inference",
        ],
        [
            "kurtosis_sqi",
            "UNKNOWN / MIXED",
            "DESCRIPTIVE / deferred",
            "DESCRIPTIVE / deferred",
            "undefined on constant data",
            "scale and polarity invariant but tails, impulse noise, morphology and bandwidth affect it",
            "retain raw audit; unbounded feature needs training-only safeguards if later admitted",
        ],
        [
            "flat_fraction",
            "LIKELY ACQUISITION-SENSITIVE",
            "DESCRIPTIVE; redesigned candidate",
            "DESCRIPTIVE",
            "support exact-constant validation, not sole gate",
            "sustained >=1s bounded-range runs; tolerance depends on units/resolution/equality",
            "future categorical sustained flag + bounded duration proportion; metadata required; current threshold not a quality cutoff",
        ],
        [
            "longest_flat_duration_seconds",
            "LIKELY ACQUISITION-SENSITIVE",
            "EXCLUDE numeric predictor",
            "EXCLUDE numeric predictor",
            "exact whole-window constant check belongs before classifier",
            "counts >=2-sample runs, including subsecond plateaus; quantization/fs/encoding cause shift",
            "auxiliary raw metadata only; never reuse unconstrained standardized duration",
        ],
        [
            "clipping_fraction",
            "LIKELY ACQUISITION-SENSITIVE",
            "DESCRIPTIVE / deferred",
            "DESCRIPTIVE / deferred",
            "only verified information-destroying hardware rail condition can reject",
            ">=0.2s extrema plateau; unknown rails heuristic; depends on units/resolution and encoding",
            "separate known-rail evidence from observed extrema; no automatic quality mapping",
        ],
        [
            "longest_clipped_run",
            "LIKELY ACQUISITION-SENSITIVE",
            "DESCRIPTIVE / deferred",
            "DESCRIPTIVE / deferred",
            "candidate seconds, not sample count",
            "rail knowledge and duration/fs; zero for fully constant signal when observed max=min",
            "prefer bounded proportion and reason metadata if prospectively admitted",
        ],
        [
            "template_correlation_mean",
            "LIKELY MORE PORTABLE",
            "PRIMARY",
            "PRIMARY",
            "no Stage-0 inference from missingness",
            "Pearson r reduces scale/polarity sensitivity; XQRS alignment, rhythm, lead and high-pass still affect values",
            "one template summary in initial model; minority poorly matching beats influence mean; retain shared missing flag",
        ],
        [
            "template_correlation_median",
            "LIKELY MORE PORTABLE",
            "AUDIT ONLY initial baseline",
            "AUDIT ONLY initial baseline",
            "no Stage-0 inference from missingness",
            "same dependencies as mean; more robust central beat but can conceal low-quality minority",
            "keep cached for correlation/gap audit; one future replacement comparison if needed, not both initially",
        ],
        [
            "low_template_correlation_fraction",
            "UNKNOWN / MIXED",
            "EXCLUDE",
            "EXCLUDE",
            "none",
            "always unavailable: no validated correlation boundary exists",
            "do not impute all-missing feature or invent a cutoff",
        ],
        [
            "signal_variance (proposed metadata)",
            "LIKELY ACQUISITION-SENSITIVE",
            "not current SQI",
            "not current SQI",
            "exact zero variance corroborates constant array",
            "amplitude scale squared; floating overflow/underflow; units and quantization",
            "raw equality authoritative; near-zero threshold requires measurement model",
        ],
        [
            "finite_sample_fraction (proposed metadata)",
            "LIKELY MORE PORTABLE",
            "not current SQI",
            "not current SQI",
            "zero finite samples invalid; partial missing has explicit cannot-evaluate reason",
            "format sentinel values may be finite; does not prove ECG exists",
            "preserve gap mask/counts and acquisition dropout flags before interpolation",
        ],
        [
            "signal_span (proposed metadata)",
            "LIKELY ACQUISITION-SENSITIVE",
            "not current SQI",
            "not current SQI",
            "exact min=max for finite nonempty segment",
            "amplitude units/resolution; extrema not proof of hardware rails",
            "do not normalize away exact constancy; no near-flat physical cutoff without units",
        ],
    ]
    table(
        "step6-feature-role-audit.csv",
        ["feature", "portability", "stageA", "stageB", "stage0", "acquisition_reason", "recommendation"],
        features,
    )
    dependencies = [
        [
            "detector_agreement_sqi",
            "XQRS AND GQRS; >=5s finite nonconstant raw",
            "both empty -> unavailable; one empty/one nonempty -> numeric 0",
            "unavailable",
            "caught detector exception -> unavailable and returned XQRS peaks empty",
            "can exist with <3 peaks; not template sufficiency",
            "not directly spectral-dependent",
            "preserve both counts/statuses; empty detections differ from exceptions; never missing=C3",
        ],
        [
            "template_correlation_mean;template_correlation_median",
            "XQRS returned through detector_agreement; >=3 input peaks AND >=3 complete refined windows; finite raw >=5s; variable template",
            "unavailable",
            "unavailable",
            "GQRS exception also discards XQRS result under current shared try",
            "unavailable if initial/complete windows <3; after degenerate/NaN correlation removal code accepts any nonempty list",
            "not directly PSD-dependent",
            "store initial/complete/valid-correlation counts and reason; future enforce prespecified support after exclusions; no threshold selected here",
        ],
        [
            "spectral_sqi",
            ">=5s finite raw; valid 5-20Hz band; positive reference power",
            "still computable without peaks",
            "zero detrended reference power -> unavailable",
            "independent of detector failure",
            "still computable",
            "feature() rejects nonfinite ratio; insufficient Nyquist or zero denominator unavailable",
            "retain band support and zero-power reason; do not replace with good value",
        ],
        [
            "baseline_wander_ratio;powerline_ratio",
            "Welch finite input and positive reference; mains known/full band for powerline",
            "still computable",
            "zero reference power -> unavailable",
            "independent",
            "still computable",
            "invalid ratio -> unavailable; unknown mains affects only powerline",
            "distinguish measurement not applicable from signal failure",
        ],
        [
            "skewness_sqi;kurtosis_sqi",
            ">=5s finite nonconstant raw",
            "still computable",
            "unavailable",
            "independent",
            "still computable",
            "independent; nonfinite moment sanitized",
            "constant/short/numeric-failure reason",
        ],
        [
            "flat_fraction;longest_flat_duration_seconds",
            "finite nonempty raw and meaningful fs; resolution optional",
            "still computable",
            "10s constant -> 1 and 10s in saved data",
            "independent",
            "still computable",
            "independent",
            "Stage-0 raw check first; current durations not learned quality truth",
        ],
        [
            "clipping_fraction;longest_clipped_run",
            "finite nonempty raw; true rails optional",
            "still computable",
            "unknown rails max=min -> both 0, not evidence of valid signal",
            "independent",
            "still computable",
            "independent",
            "separate hardware rail certainty from heuristic plateau",
        ],
        [
            "low_template_correlation_fraction",
            "no validated boundary configured",
            "always unavailable",
            "always unavailable",
            "always unavailable",
            "always unavailable",
            "always unavailable",
            "exclude from model",
        ],
        [
            "ALL current SQIs",
            "extract_features precheck",
            "not a missing-input test",
            "constant differs from nonfinite",
            "not applicable",
            "not applicable",
            "empty input OR ANY nonfinite raw sample -> all 13 unavailable before SQI code",
            "Stage 0 cannot-evaluate; partial missing is not automatically total no-information; no interpolation in Step 6",
        ],
    ]
    table(
        "step6-missingness-dependency.csv",
        [
            "features",
            "dependency",
            "no_peaks",
            "flat",
            "detector_failure",
            "insufficient_beats",
            "nonfinite_spectral_or_raw",
            "future_policy",
        ],
        dependencies,
    )
    return target_rows, roles, features


def build():
    assert (REPORTS / "step6-preservation-before.json").exists(), "Capture integrity first"
    counts, _predictions, mapping, _qdb, template_rows = counts_and_evidence()
    audit = read("step5-ecgassess-audit.json")
    with zipfile.ZipFile(ROOT / "backend/training5/ECGAssess-main.zip") as archive:
        local = office_evidence(archive)
        rows, overlap = lineage(mapping, archive, audit)
    output("step6-source-lineage.csv", rows)
    output("step6-template-redundancy.csv", template_rows)
    output(
        "step6-provenance-evidence.json",
        {
            "status": "unresolved provenance conflict",
            "protocol_status": "protocol provenance incomplete",
            "local_office_and_code_evidence": local,
            "annotation_order": audit["annotation_checks"][0]["annotation_lead_order"],
            "source_order": audit["source_headers"][0]["native_lead_order"],
            "retained_annotation_display_visually_inspected": "step5-ecgassess-annotation-display.png",
            "exact_annotator_count": None,
            "exact_qrs_question": None,
            "adjudication": None,
            "annotation_filter_and_display_protocol": None,
            "no_silent_relabel": True,
            "source_overlap": overlap,
            "scope": "Read retained README/workbook/slide evidence plus two Python files and Office XML/notes; no external ECGAssess protocol inferred from toolbox code.",
        },
    )
    specifications()
    split = read("butqdb-split-audit.json")["partitions"]
    train = split["train"]["subjects"]
    folds = [{"held_out_subject": s, "training_subjects": [t for t in train if t != s]} for s in train]
    holdout = {
        "status": "NO_CERTIFIED_UNTOUCHED_FINAL_TEST_AVAILABLE",
        "original_qdb_partitions_preserved": {k: v["subjects"] for k, v in split.items()},
        "development_training_subjects": train,
        "development_folds": folds,
        "fold_policy": "Leave-one-subject-out within original nine training subjects; no outcome-based fold search; undefined one-class metrics reported NA",
        "original_validation_role": "known validation after lock; excluded from fitting, calibration and threshold selection",
        "original_test_role": "known source benchmark after lock; excluded from fitting, calibration and threshold selection; already exposed",
        "ecgassess_evaluation_role": "known exposed benchmark; never final untouched or fit/calibration/threshold-selection data",
        "forbidden_training_populations": [
            "Challenge2011",
            "ECGAssess",
            "Challenge2017",
            "MIT_BIH",
            "NSTDB",
            "future independent source",
        ],
        "currently_untouched_final_subjects": [],
        "future_final_source": {
            "available": False,
            "identifiers": [],
            "selection_basis": "independently recruited/reviewed records selected by acquisition/subject coverage before model outputs",
            "exclude": "all development/review-pilot subjects and source/duplicate/derivative components; every previously inspected record",
            "seal": "independent custodian holds subject IDs, raw/normalized hashes and labels; register manifest digest before Step-7 model selection; final inference only after model, calibration, thresholds and code lock",
            "sample_size": "prospective precision design based on subject clusters and unreliable-event coverage; not an arbitrary clinical success cutoff",
            "if_unavailable": "controlled experiments may proceed with exploratory claims; final replacement/deployment claim remains blocked",
        },
        "reserve_existing_qdb_subjects": "no current QDB subject can truthfully be called untouched after Steps 3/4; retain 104/111/115 as fit-excluded known benchmark, not new final holdout",
        "calibration": "optional sigmoid; inner grouped OOF on outer-training subjects only; evaluate on outer held-out subject; no calibrator assessed on its own training scores",
        "thresholds": None,
        "acceptance_cutoffs": None,
    }
    output("step6-holdout-plan.json", holdout)
    design = {
        "step": 6,
        "status": "design_only",
        "decision": "GO",
        "decision_scope": "controlled native BUT-QDB experimental retraining only; not final target validation, replacement or deployment",
        "not_started": "Step 7",
        "architecture": "Stage 0 deterministic validity -> Stage A QRS usability -> conditional Stage B morphology, plus abstention",
        "first_experiment": "A: validate deterministic Stage-0 specification; no learned fitting",
        "first_learned_model": {
            "experiment": "B",
            "family": "L2-regularized binary logistic regression",
            "target_positive": "QRS unreliable: native QDB consensus C3",
            "target_negative": "QRS usable: native QDB consensus C1/C2",
            "training_source": "original QDB train subjects only; Stage-0 available windows",
            "features": ["spectral_sqi", "detector_agreement_sqi", "template_correlation_mean"],
            "missingness": "training-only medians and explicit flags; preserve raw reason codes; unseen patterns -> abstain",
            "scaling": "natural bounded scales; no variance scaling for rare binary flags; no frozen-model scalers reused",
            "regularization": "one L2 baseline; pin solver/library/regularization in Step-7 run protocol before fitting; no grid in primary experiment",
            "threshold": None,
        },
        "stageB_features": [
            "spectral_sqi",
            "detector_agreement_sqi",
            "template_correlation_mean",
            "baseline_wander_ratio",
        ],
        "stage0_policy": {
            "exact_constant": "signal-invalid; bypass learned stages; preserve raw waveform and reason; no cardiac diagnosis",
            "empty_or_zero_finite": "signal-invalid/no information",
            "invalid_timebase_or_unsupported_input": "cannot evaluate; distinguish from no-information",
            "partial_nonfinite": "cannot evaluate under current full-finite extractor; retain missing mask; future gap-aware support needs separate validation",
            "near_constant_partial_dropout_clipping": "no arbitrary hard quality threshold; descriptor/review/abstention until validated",
            "new_thresholds": None,
        },
        "missingness_policy": "combine Stage-0 routing, reason-specific flags, training-only imputation, explicit uncertainty; never missing=Class3",
        "flatline_feature_policy": "exact whole-window constant gate; proposed sustained categorical/proportion descriptors with known-resolution metadata; existing exact-duration predictor audit-only",
        "baseline_ratio_policy": "exclude initial Stage A; retain descriptive and initial Stage B predictor; no universal sign or monotonic constraint",
        "template_policy": "mean only in initial A/B; median and mean-minus-median gap for audit; no correlated pair in first baseline",
        "primary_subject_balancing": {
            "formula": "w_i = 1 / (2 * S_y * n_(subject,y)); normalize to mean 1 inside fit partition",
            "meaning": "equal total mass per target class, then equal mass per represented subject within class; compute anew after Stage-0 eligibility",
            "caution": "two C3 windows in subject 113 remain only two observations; weighting adds no diversity; report effective sample size and temporal dependence",
            "not_combined_with": "automatic class_weight or oversampling; no double correction",
        },
        "step5_exact_counts": counts,
        "template_redundancy": template_rows,
        "source_overlap": overlap,
        "provenance": {
            "lead_identity": "unresolved provenance conflict",
            "protocol": "protocol provenance incomplete",
            "excluded_annotation_columns": [4, 5],
            "excluded_leads": 900,
            "ecgassess_training_allowed": False,
        },
        "holdout_status": holdout["status"],
        "human_review_pilot": {
            "units": 60,
            "qdb": 24,
            "ecgassess": 24,
            "external_stress": 12,
            "reviewers": "two independent ECG-qualified reviewers if feasible; third adjudicator for unresolved disagreement",
            "qdb_diversity": "all seven C3 subjects; include C1/C2; subject 113 scarcity disclosed; reuse Step-4 24-panel packet",
            "ecgassess_diversity": "24 distinct records if feasible; 8 flat, 8 nonflat unacceptable, 8 acceptable; rotate ten unambiguous lead types",
            "external_diversity": "12 distinct MIT-BIH subjects with original/bw/ma/em examples; 201/202 grouped; not SNR truth",
            "questions": "separate validity, QRS usability, conditional morphology; yes/no/indeterminate; mark uncertain intervals",
            "role": "development protocol pilot only, never untouched final test; no review performed",
        },
        "official_semantic_crosschecks": [
            {
                "url": "https://physionet.org/content/butqdb/1.0.0/",
                "use": "native consensus class semantics; Step-4 retained evidence corroborated",
            },
            {
                "url": "https://physionet.org/content/challenge-2017/1.0.0/",
                "use": "rhythm task and acquisition context only; retained v3 counts authoritative",
            },
            {
                "url": "https://physionet.org/content/challenge-2011/1.0.0/",
                "use": "source identity only; local audit supplies accounting",
            },
        ],
        "compute": {
            "new_inference": 0,
            "sqi_recomputation": 0,
            "waveform_extraction": 0,
            "training": 0,
            "cv_runs": 0,
            "threshold_searches": 0,
            "new_analysis": "cached template pair correlations/gaps, counts, source ID joins and metadata text search only",
        },
    }
    output("step6-retraining-design.json", design)
    print(
        json.dumps(
            {"built": True, "decision": design["decision"], "lineage_rows": len(rows), "counts": counts},
            indent=2,
        )
    )


def verify():
    counts, _p, mapping, _q, template = counts_and_evidence()
    design, holdout = read("step6-retraining-design.json"), read("step6-holdout-plan.json")
    assert design["step5_exact_counts"] == counts
    assert design["template_redundancy"] == template
    assert design["provenance"]["excluded_annotation_columns"] == [4, 5]
    assert design["first_learned_model"]["threshold"] is None
    assert design["decision"] == "GO" and design["not_started"] == "Step 7"
    roles = frame("step6-dataset-roles.csv")
    fit = roles[roles.stageA_training.eq("YES") | roles.stageB_training.eq("YES")]
    assert fit.dataset.tolist() == ["BUT_QDB"]
    assert not fit.final_holdout.str.startswith("RESERVED").any()
    original = read("butqdb-split-audit.json")["partitions"]
    train = set(holdout["development_training_subjects"])
    assert train == set(original["train"]["subjects"])
    for split in ["validation", "test"]:
        assert train.isdisjoint(original[split]["subjects"])
    for f in holdout["development_folds"]:
        assert f["held_out_subject"] not in f["training_subjects"]
        assert set(f["training_subjects"]) | {f["held_out_subject"]} == train
    assert not holdout["currently_untouched_final_subjects"]
    harmonization = frame("step6-label-harmonization.csv")
    allowed = {"DIRECT", "PROXY", "WEAK PROXY", "UNUSABLE / DO NOT MAP"}
    for column in ["stage0_mapping", "stageA_mapping", "stageB_mapping"]:
        assert set(harmonization[column]) <= allowed
    assert len(frame("step6-feature-role-audit.csv")) == 16
    lines = frame("step6-source-lineage.csv")
    ecg = lines[lines.child_population.eq("ECGAssess")]
    assert len(ecg) == 1000 and not ecg.parent_record_id.duplicated().any()
    verified = ecg[ecg.identity_status.eq("numerically_verified_all_12")]
    assert set(verified.parent_record_id) == set(mapping.record_id)
    assert verified.exposure_or_split.value_counts().to_dict() == {"evaluation": 350, "development": 100}
    stress = lines[lines.child_population.eq("Step2_NSTDB_mixtures") & lines.parent_population.eq("MIT_BIH")]
    assert len(stress) == 144 and stress.canonical_group.nunique() == 47
    assert stress[stress.parent_record_id.isin(["201", "202"])].canonical_group.eq("mitbih:201_202").all()
    assert lines.child_population.eq("official_NSTDB").sum() == 12
    # Check every protected old artifact, including cached waveforms, against the pre-design manifest.
    before = read("step6-preservation-before.json")
    after = {k: digest(ROOT / k) for k in before}
    changed = [k for k in before if before[k] != after[k]]
    assert not changed, changed
    output("step6-preservation-after.json", after)
    required = [
        "step6-retraining-design.json",
        "step6-target-definitions.csv",
        "step6-label-harmonization.csv",
        "step6-dataset-roles.csv",
        "step6-feature-role-audit.csv",
        "step6-missingness-dependency.csv",
        "step6-source-lineage.csv",
        "step6-holdout-plan.json",
        "step6-step7-experiment-plan.md",
        "step6-retraining-design-report.md",
        "step6-provenance-evidence.json",
        "step6-template-redundancy.csv",
    ]
    assert all((REPORTS / name).is_file() for name in required)
    flags = {
        "no_" + action: True
        for action in [
            "retraining",
            "recalibration",
            "threshold_changes",
            "runtime_changes",
            "frontend_changes",
            "step1_changes",
            "step2_changes",
            "step3_changes",
            "step4_changes",
            "step5_changes",
            "sqi_recomputation",
            "inference_rerun",
            "waveform_extraction",
            "browser_tests",
            "frontend_tests",
            "full_backend_tests",
            "cv",
            "hyperparameter_search",
            "deployment",
            "step7_execution",
        ]
    }
    output(
        "step6-verification.json",
        {
            "passed": True,
            "protected_file_count": len(before),
            "all_frozen_hashes_unchanged": True,
            "changed_protected_files": changed,
            "historical_step5_manifest_verified_before_design": True,
            "model_sha256": {
                k: v
                for k, v in after.items()
                if k
                in [
                    "backend/research/models/butqdb-sqi-v2-research.json",
                    "backend/research/models/challenge2017-noise-sqi-v1.json",
                    "backend/research/models/challenge2011-sqi-v2-research.json",
                ]
            },
            "checks": [
                "exact saved Step-5 counts",
                "900 ambiguous leads remain excluded",
                "included label cells unchanged",
                "450 numerical-source matches / 1000 record-lineage rows",
                "all MIT-BIH noisy derivatives inherit subject; 201/202 co-grouped",
                "12 official NSTDB derivatives linked",
                "dataset fit/final roles disjoint",
                "original QDB fit exclusions preserved",
                "nine future subject folds disjoint",
                "no certified untouched source invented",
                "harmonization mapping vocabulary",
                "all 13 existing SQIs plus three prospective metadata fields audited",
                "template summaries recompute from cached values",
                "all required artifacts exist",
                "protected SHA256 equality",
            ],
            "checks_scope": "static design and cached-evidence assertions; future leakage checklist is not yet executed against a Step-7 training run",
            "step5_counts": counts,
            "source_overlap_records": 450,
            "lineage_total_rows": len(lines),
            "output_sha256": {p.name: digest(p) for p in sorted(REPORTS.glob("step6-*")) if p.is_file()},
            "implementation_sha256": {Path(__file__).relative_to(ROOT).as_posix(): digest(Path(__file__))},
            **flags,
            "limitations": [
                "unresolved provenance conflict",
                "protocol provenance incomplete",
                "no certified untouched final test",
                "QDB C3 subject scarcity",
                "hierarchy superiority untested",
                "no new expert labels",
            ],
        },
    )
    print(
        json.dumps(
            {
                "passed": True,
                "protected_files": len(before),
                "all_frozen_hashes_unchanged": True,
                "required_artifacts": len(required),
                "no_step7_execution": True,
            }
        )
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--phase", choices=["build", "verify"], required=True)
    args = parser.parse_args()
    build() if args.phase == "build" else verify()
