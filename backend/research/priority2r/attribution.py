"""Explicit opportunity-path attribution, separated from counterfactual recovery.

An annotation does not identify a physiological QRS in an energy waveform. The
primary stage is the first stage leaving no spatially feasible candidate path.
The opportunity set uses only the frozen matching tolerance and refinement support.
Single-mechanism ablations, reported separately, establish actual recovery/loss.
"""

import numpy as np

from research.priority2.evaluation import TOLERANCE_SECONDS

STAGES = [
    "matched",
    "no_nearby_candidate",
    "candidate_distance_suppression",
    "below_threshold",
    "refinement_displacement",
    "endpoint_rejection",
    "refined_peak_competition",
    "returned_outside_tolerance",
    "one_to_one_conflict",
    "other_traced_or_unresolved",
]


class ReferenceAttributor:
    def __init__(self, trace):
        self.trace = trace
        self.rows = trace.candidate_rows()
        self.samples = np.array([row["candidate_local"] for row in self.rows], dtype=int)
        self.final_by_peak = {row["peak_local"]: row for row in self.rows if row.get("final_survivor")}

    def reference(self, original_sample, matched_offset=None):
        trace = self.trace
        local = int(original_sample - trace.offset)
        if not 0 <= local < len(trace.ecg):
            raise ValueError("Reference is outside this observed processing span")
        tolerance = TOLERANCE_SECONDS * trace.fs
        radius = max(1, round(0.1 * trace.fs)) if trace.config.refinement else 0
        low, high = local - tolerance - radius, local + tolerance + radius
        left, right = np.searchsorted(self.samples, [low, high], side="left")
        if right < len(self.samples) and self.samples[right] == high:
            right += 1
        opportunities = self.rows[left:right]
        separated = [row for row in opportunities if row["distance_kept"]]
        chosen = [row for row in separated if row["above_threshold"]]
        refined_near = [row for row in chosen if abs(row["peak_local"] - local) <= tolerance]
        endpoint_survived = [row for row in refined_near if row["decision"] != "endpoint_rejection"]
        nearby_final = [row for row in endpoint_survived if row.get("final_survivor")]
        evidence = None
        if matched_offset is not None:
            stage = "matched"
            evidence = self.final_by_peak.get(int(local + matched_offset))
            assert evidence is not None
        elif nearby_final:
            stage, pool = "one_to_one_conflict", nearby_final
        elif not opportunities:
            stage, pool = "no_nearby_candidate", []
        elif not separated:
            stage, pool = "candidate_distance_suppression", opportunities
        elif not chosen:
            stage, pool = "below_threshold", separated
        elif not refined_near:
            within_before = [row for row in chosen if abs(row["candidate_local"] - local) <= tolerance]
            stage = "refinement_displacement" if within_before else "returned_outside_tolerance"
            pool = within_before or chosen
        elif not endpoint_survived:
            stage, pool = "endpoint_rejection", refined_near
        else:
            stage, pool = "refined_peak_competition", endpoint_survived
        if evidence is None and pool:
            # Representative evidence is deterministic; every opportunity ID is also retained.
            evidence = min(
                pool,
                key=lambda row: (
                    abs(row.get("peak_local", row["candidate_local"]) - local),
                    abs(row["candidate_local"] - local),
                    row["candidate_local"],
                ),
            )
        qrs = trace.arrays.get("qrs")
        energy = trace.arrays.get("energy")
        thresholds = trace.arrays.get("thresholds")
        amplitude_radius = max(1, round(0.1 * trace.fs))
        qrs_slice = (
            qrs[max(0, local - amplitude_radius) : min(len(trace.ecg), local + amplitude_radius + 1)]
            if qrs is not None
            else None
        )
        threshold = evidence["threshold"] if evidence else None
        candidate_energy = evidence["energy"] if evidence else None
        ratio_ok = (
            threshold is not None
            and np.isfinite(threshold)
            and threshold > 0
            and np.isfinite(candidate_energy)
        )
        return {
            "sample": int(original_sample),
            "local_sample": local,
            "stage": stage,
            "matched": matched_offset is not None,
            "offset_samples": matched_offset,
            "span_start": trace.offset,
            "span_end": trace.offset + len(trace.ecg),
            "span_distance_samples": min(local, len(trace.ecg) - 1 - local),
            "opportunity_window_lower_local": low,
            "opportunity_window_upper_local": high,
            "opportunity_candidates_local": [row["candidate_local"] for row in opportunities],
            "opportunities": len(opportunities),
            "after_separation": len(separated),
            "after_threshold": len(chosen),
            "refined_within_tolerance": len(refined_near),
            "after_endpoint": len(endpoint_survived),
            "returned_within_tolerance": len(nearby_final),
            "suppressed_opportunities": sum(not row["distance_kept"] for row in opportunities),
            "evidence_candidate_local": evidence["candidate_local"] if evidence else None,
            "evidence_candidate_original": evidence["candidate_original"] if evidence else None,
            "candidate_energy": candidate_energy,
            "candidate_threshold": threshold,
            "energy_threshold_ratio": float(candidate_energy / threshold) if ratio_ok else None,
            "ratio_unavailable_reason": None
            if ratio_ok
            else "no_candidate_or_nonpositive_nonfinite_threshold",
            "threshold_was_evaluated": evidence["threshold_evaluated"] if evidence else None,
            "suppressed_by_local": evidence.get("suppressed_by_local") if evidence else None,
            "refined_sample": evidence.get("peak_original") if evidence else None,
            "refinement_shift_samples": evidence.get("displacement_samples") if evidence else None,
            "refinement_median": evidence.get("local_median") if evidence else None,
            "refinement_peak_minus_median": evidence.get("peak_minus_median") if evidence else None,
            "actual_decision": evidence.get("decision") if evidence else None,
            "qrs_max_abs_in_existing_refinement_radius": float(np.max(np.abs(qrs_slice)))
            if qrs_slice is not None
            else None,
            "energy_at_reference_diagnostic": float(energy[local]) if energy is not None else None,
            "threshold_at_reference_diagnostic": float(thresholds[local]) if thresholds is not None else None,
            "attribution_scope": "algorithmic_opportunity_path; physiological_identity_not_established",
        }
