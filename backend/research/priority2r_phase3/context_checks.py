"""Additional checks already specified by the sealed context-audit protocol."""

import pandas as pd

from research.priority2r_phase3.common import DOCS, IDS, OLD, OUT, P2, VARIANTS, read, require_protocol, save


def run():
    require_protocol()
    cases = [row for row in read(P2 / "gap-manifest.json") if row["family"] == "short_span"]
    rows = []
    for case in cases:
        start, end = case["gaps"][0][1], case["gaps"][1][0]
        peaks = {}
        for identity in IDS:
            stored = read(OLD / "experiments/gaps" / case["case_id"] / f"{VARIANTS[identity]}.json")
            island = [tr for tr in stored["traces"] if tr["start"] == start and tr["end"] == end]
            assert len(island) <= 1
            peaks[identity] = island[0]["final_original"] if island else None
        assert peaks["R2R-C01"] == peaks["R2R-C02"] == peaks["baseline"]
        rows.append(
            {
                "case_id": case["case_id"],
                "start": start,
                "end": end,
                "island_samples": end - start,
                "processable": peaks["baseline"] is not None,
                "original_peak_samples": peaks["baseline"],
                "all_three_exactly_equal": True,
            }
        )
    assert len(rows) == 112
    save(
        DOCS / "phase3-short-span-peak-equality.json",
        {
            "status": "passed",
            "cases": rows,
            "source": "Frozen Phase 2 peak arrays exactly regenerated and hash-verified by Phase 3 raw replay",
            "scientific_sufficiency": "unresolved",
        },
    )
    blocks = pd.read_csv(OUT / "c01-block-audit.csv.gz", float_precision="round_trip")
    summary = []
    for clipped, group in blocks.groupby("support_clipped_vs_full"):
        values = group.threshold_difference_full.abs()
        summary.append(
            {
                "support_clipped_vs_full": bool(clipped),
                "blocks": len(group),
                "threshold_exactly_equal_full": int(group.threshold_equal_full.sum()),
                "absolute_threshold_difference_p50": float(values.quantile(0.5)),
                "absolute_threshold_difference_p95": float(values.quantile(0.95)),
                "absolute_threshold_difference_max": float(values.max()),
            }
        )
    save(
        DOCS / "phase3-c01-support-differences.json",
        {
            "rows": summary,
            "units": "Frozen squared-gradient integrated-energy units",
            "interpretation": "Descriptive exact differences; no negligible-error cutoff, safe distance, or reliability tolerance introduced",
        },
    )


if __name__ == "__main__":
    run()
