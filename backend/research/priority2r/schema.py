"""Write the trace and attribution contracts, independently of measured outcomes."""

from research.priority2r.io import DOCS
from research.priority2r.phase1 import immutable


def write_schema():
    immutable(
        DOCS / "trace-schema.json",
        {
            "version": 1,
            "implementation": "AST instrumentation of SHA-pinned app.processing.peaks.detect_r_peaks in a private function namespace; production modules/files are untouched",
            "baseline_equivalence": "Every numerical operation and original branch is preserved under default config; added callbacks observe arrays/locals and return the same objects",
            "coordinate_system": "Integer original grid; local + observed-span start = original; half-open sample intervals",
            "array_fields": {
                "display_filtered": "Actual display-filtered span input, mV on the exposed reference ECG",
                "qrs": "Actual 5–18 Hz detector-band output (or explicitly labeled diagnostic oracle substitution)",
                "gradient": "Actual np.gradient(qrs), per-sample derivative, not time-normalized",
                "squared_gradient": "Actual squared gradient consumed by the integration stage",
                "energy": "Actual 120 ms uniform_filter1d output, default reflect mode",
                "thresholds": "Actual positive-floored threshold applied by sample",
                "chosen": "Actual post-distance, above-threshold candidate indices",
            },
            "threshold_blocks": "Nominal anchor, clipped assignment/support in local and original coordinates, actual median/threshold and partial-block flag",
            "candidate_rows": "All actual SciPy local maxima; actual retained candidates, energies, evaluated threshold, suppressed-by sample, and refinement/decision lineage when reached",
            "suppression": "Diagnostic replay of installed SciPy distance selector logs first remover; exact retained mask is asserted against installed compiled selector every time; detector uses real find_peaks output",
            "refinement": "Actual inclusive ±100 ms search interval, ±300 ms median context with upper endpoint excluded, used median, selected extremum/sign, displacement, previous-candidate/refined energies and actual decision",
            "refinement_candidates": "Every integer sample in the stored search interval; waveform plus used median reconstructs all absolute-deviation candidates, including argmax tie behavior",
            "decision_values": [
                "endpoint_rejection",
                "append",
                "replace_previous",
                "competition_rejected",
                "replaced_later",
            ],
            "final_peaks": "Local and original coordinates with candidate lineage; experimental extrema, not validated anatomical R landmarks",
            "unused_values": "A suppressed candidate's threshold and energy/threshold ratio are diagnostic only, marked threshold_evaluated=false; no causal threshold claim is made for that path",
            "flat_shortcut": "Only display_filtered is present when the real flat-input shortcut skips all detector stages",
            "availability": "Numerically unprocessable observed spans have separate insufficient_filter_context records, no fabricated detector arrays or ordinary FN",
            "storage": "All full-span arrays exposed during execution; lossless per-array hashes and reproducible recipes for each span. Full baseline arrays, event streams and selected trace windows stay in ignored research/results/priority2r.",
        },
    )
    immutable(
        DOCS / "attribution-definitions.json",
        {
            "primary_rule": "First actual stage leaving no spatially feasible candidate path; exactly one primary category per eligible reference",
            "opportunity_set": "Actual energy local maxima within inclusive frozen 150 ms tolerance plus existing ±100 ms refinement support; these are algorithmic opportunities, not identified physiological QRS complexes",
            "ordered_path": [
                "local maximum exists",
                "survives SciPy minimum separation",
                "passes actual threshold",
                "refines inside frozen matching tolerance",
                "survives endpoint rule",
                "survives refined-peak competition",
                "one-to-one match",
            ],
            "no_nearby_candidate": "No actual local maximum in that reachable opportunity set",
            "candidate_distance_suppression": "All candidate paths in the opportunity set removed by actual initial distance selection",
            "below_threshold": "At least one path survives separation but none passes the used threshold",
            "refinement_displacement": "A within-tolerance candidate reaches refinement but no opportunity produces an in-tolerance extremum",
            "returned_outside_tolerance": "Refinement is reached, but both the entering candidate and selected extremum lie outside tolerance for this reference",
            "endpoint_rejection": "One or more actually refined in-tolerance extrema exist, and every such path is rejected at the endpoint rule",
            "refined_peak_competition": "An in-tolerance extremum survives the endpoint rule but is rejected/replaced by actual refined-peak competition",
            "one_to_one_conflict": "An in-tolerance final detection exists but the frozen one-to-one comparator assigns it to another reference",
            "evidence_selection": "Retain every opportunity candidate ID; representative evidence minimizes refined distance, then entering-candidate distance, then candidate sample",
            "secondary_contributors": "All suppressed opportunities and actual per-candidate decisions remain visible even when a different stage is primary",
            "causal_limit": "Stage attribution identifies where algorithmic opportunities end. It is not proof that an eliminated local maximum was the physiological beat or would recover a match if restored. Actual paired single-mechanism recovery/loss counts are separate causal evidence.",
            "qrs_amplitude": "Maximum absolute detector-band amplitude within the existing ±100 ms refinement radius around a reference; descriptive, not an additional detector decision",
            "energy_ratio": "Representative candidate energy divided by its actual finite positive threshold; otherwise null with explicit reason. Suppressed paths label that threshold diagnostic rather than evaluated.",
            "reference_spacing": "Previous/next annotated-reference spacing inside the same eligible observed span; descriptive, never used at detector runtime or as product RR",
            "false_positive_morphology": "Unavailable; no inferred true beat class for unmatched detections",
            "availability": "Gap-excluded, flutter-excluded and observed-but-unprocessable references stay outside ordinary false-negative attribution",
        },
    )


if __name__ == "__main__":
    write_schema()
