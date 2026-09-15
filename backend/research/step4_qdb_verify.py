"""Verify saved Step-4 artifacts without rerunning the audit or waveform preparation."""

import json
import xml.etree.ElementTree as ET

import numpy as np
import pandas as pd
from PIL import Image

from research.step4_qdb_target_audit import (
    FEATURES_EXTRA,
    MODEL,
    REPORTS,
    ROOT,
    clean,
    digest,
    feature_space,
    load_source,
    preservation_check,
    read,
    reference_table,
    require,
    select_native,
    select_severe,
)


def csv(name):
    return pd.read_csv(
        REPORTS / name, dtype={"subject_id": str, "recording_id": str}, float_precision="round_trip"
    )


def main():
    model = read(MODEL)
    source, _, _ = load_source(model)
    source["native_id"] = source.recording_id + ":" + source.start_sample.astype(str)
    selected = csv("step4-qdb-native-audit-windows.csv")
    expected, _ = select_native(source)
    require(expected.native_id.tolist() == selected.native_id.tolist(), "Saved native selection mismatch")
    require(
        (
            source.set_index("native_id").loc[selected.native_id].quality_class.to_numpy()
            == selected.quality_class
        ).all(),
        "Saved native labels differ",
    )
    weight = selected[selected.quality_class == 3].groupby("subject_id").class_subject_weight.sum()
    require(np.allclose(weight, 1 / 7), "Saved subject balance mismatch")
    new_reference = reference_table(source, model["feature_list"] + FEATURES_EXTRA)
    saved_reference = csv("step4-qdb-subject-balanced-reference.csv")
    numeric = new_reference.select_dtypes(include="number").columns
    require(
        np.allclose(new_reference[numeric], saved_reference[numeric], rtol=0, atol=1e-12, equal_nan=True),
        "Saved weighted reference mismatch",
    )
    severe = csv("step4-qdb-detector-reference-comparison.csv")
    stress = csv("step4-qdb-step2-severe-audit-windows.csv")
    require(
        select_severe(severe)[0].stress_id.tolist() == stress.stress_id.tolist(),
        "Saved stress selection mismatch",
    )
    contributions = csv("step4-qdb-selected-logit-contributions.csv")
    names = model["feature_list"] + [f"{name}__missing" for name in model["feature_list"]]
    _, z, co, logits = feature_space(stress, model)
    errors = []
    for i, (_, row) in enumerate(stress.iterrows()):
        parts = contributions[
            (contributions.condition == f"{row.noise_type}_-6") & (contributions.window_id == row.window_id)
        ].set_index("feature")
        require(
            len(parts) == len(names) + 1 and parts.index.is_unique, "Incomplete cached contribution slice"
        )
        errors.append(float(np.max(np.abs(parts.loc[names, "standardized_value"].to_numpy() - z[i]))))
        for cls in range(3):
            errors.append(
                float(
                    np.max(np.abs(parts.loc[names, f"class{cls + 1}_contribution"].to_numpy() - co[i, cls]))
                )
            )
            errors.append(abs(float(parts[f"class{cls + 1}_contribution"].sum()) - logits[i, cls]))
    require(max(errors) < 1e-12, "Reused Step-3 contributions differ")
    manifest = csv("step4-review-manifest.csv")
    key = csv("step4-review-answer-key.csv")
    require(len(manifest) == len(key) == 24 and manifest.audit_case_id.is_unique, "Review manifest coverage")
    require(manifest.audit_case_id.tolist() == key.audit_case_id.tolist(), "Blinded/key identity mismatch")
    require(
        set(manifest.columns)
        == {
            "audit_case_id",
            "waveform",
            "qrs_identifiability_response",
            "morphology_interpretability_response",
            "reviewer_notes",
        },
        "Blinded field leak",
    )
    require(manifest.iloc[:, 2:].isna().all().all(), "Fabricated human response")
    blind = (REPORTS / "step4-review-packet/index.html").read_text(encoding="utf-8")
    require(
        all(
            term not in blind
            for term in ("subject_id", "SNR", "p3=", "Class 3", "answer-key", "objective_failure", "MIT_BIH")
        ),
        "Primary review metadata leak",
    )
    for path in manifest.waveform:
        with Image.open(REPORTS / path) as image:
            require(image.size == (1920, 360), "Malformed panel dimensions")
            image.verify()
    require(key[key.dataset == "MIT_BIH_NSTDB"].quality_class.isna().all(), "Stress given a native label")
    require(
        key[(key.dataset == "BUT_QDB") & (key.quality_class == 3)].subject_id.nunique() == 7,
        "Missing native C3 subject from packet",
    )
    spectra = csv("step4-qdb-review-spectral-diagnostics.csv")
    require(
        len(spectra) == 24 and spectra.cached_spectral_ratio_max_error.max() < 1e-12, "Panel spectral parity"
    )
    tree = ET.parse(REPORTS / "step4-qdb-targeted-tests.xml")
    suites = list(tree.getroot().iter("testsuite"))
    require(sum(int(s.attrib.get("tests", 0)) for s in suites) == 8, "Wrong targeted test count")
    require(
        all(int(s.attrib.get("failures", 0)) == int(s.attrib.get("errors", 0)) == 0 for s in suites),
        "Targeted tests failed",
    )
    print(
        "Saved selections, weights, contribution slices, review blinding and 24 panels verified", flush=True
    )
    final_preservation = preservation_check()
    previous = read(REPORTS / "step4-qdb-preservation-after.json")
    require(previous == final_preservation["after"], "Final preservation differs from audit completion")
    verification = read(REPORTS / "step4-qdb-verification.json")
    verification.update(
        {
            "targeted_tests": {"passed": 8, "failed": 0, "report": "step4-qdb-targeted-tests.xml"},
            "saved_artifact_checks": {
                "passed": True,
                "weighted_reference_recomputed": True,
                "native_and_stress_selections_reproduced": True,
                "reused_contribution_max_error": max(errors),
                "review_manifest_blinding_checked": True,
                "review_pngs_validated": 24,
                "expert_responses_blank": True,
                "small_panel_psd_ratio_parity_max_error": spectra.cached_spectral_ratio_max_error.max(),
                "weighted_quantile_replication_roundoff_fix_changes_saved_dataset_quantiles": False,
            },
            "preservation_rechecked_after_final_tests": True,
            "audit_code_sha256": {
                str(p.relative_to(ROOT).as_posix()): digest(p)
                for p in sorted((ROOT / "backend/research").glob("step4_*.py"))
            },
            "output_sha256": {
                p.relative_to(REPORTS).as_posix(): digest(p)
                for p in sorted(REPORTS.rglob("*"))
                if p.is_file()
                and (p.name.startswith("step4-") or "step4-review-packet" in p.parts)
                and p.name != "step4-qdb-verification.json"
            },
        }
    )
    (REPORTS / "step4-qdb-verification.json").write_text(
        json.dumps(clean(verification), indent=2, allow_nan=False) + "\n", encoding="utf-8"
    )
    print(
        f"PASS: 8 targeted tests, all artifacts, and {final_preservation['protected_files']} unchanged protected hashes",
        flush=True,
    )


if __name__ == "__main__":
    main()
