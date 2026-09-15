"""Small Step-4 waveform packet: 24 cases, one raw PNG per case, separate keys.

Only selected native waveform bytes are retained. No detector or SQI-pipeline inference.
Small descriptive PSD diagnostics use the saved panel arrays only.
"""

import hashlib
import html
import json
import zipfile

import numpy as np
import pandas as pd

from research.step4_qdb_target_audit import REPORTS, clean, require, stable_key, write_csv

QUESTION = "Are QRS complexes reliably identifiable throughout this 10-second ECG segment?"
MORPHOLOGY = "Is detailed P-QRS-T morphology adequately interpretable?"


def array_hash(values):
    return hashlib.sha256(np.asarray(values, dtype="<f8").tobytes()).hexdigest()


def packet_cases(native, stress, pairs):
    rows = []
    for subject, c3 in native[native.quality_class == 3].groupby("subject_id", sort=True):
        anchor = c3.sort_values(["recording_id", "start_sample"]).iloc[len(c3) // 2]
        matched = pairs[(pairs.c3_id == anchor.native_id) & (pairs["class"] == 2)].iloc[0].matched_id
        for row in (anchor, native[native.native_id == matched].iloc[0]):
            item = row.to_dict()
            item.update(dataset="BUT_QDB", identity="qdb:" + row.native_id)
            rows.append(item)
    for subject in ("105", "111"):
        row = native[(native.subject_id == subject) & (native.quality_class == 1)].iloc[1]
        rows.append(row.to_dict() | {"dataset": "BUT_QDB", "identity": "qdb:" + row.native_id})
    used = set()
    for (noise, subset), group in stress.groupby(["noise_type", "subset"], sort=True):
        ranked = group.assign(already_used=group.subject_id.isin(used)).sort_values(
            ["already_used", "selection_hash"]
        )
        for _, row in ranked.head(2).iterrows():
            used.add(row.subject_id)
            rows.append(row.to_dict() | {"dataset": "MIT_BIH_NSTDB", "identity": "stress:" + row.stress_id})
    rows.sort(key=lambda row: stable_key("blind-order:" + row["identity"]))
    require(len(rows) == 24 and len({r["identity"] for r in rows}) == 24, "Packet case coverage")
    for i, row in enumerate(rows, 1):
        row["audit_case_id"] = f"AUD-{i:03d}"
    return rows


def native_waveforms(cases, audit, headers):
    values, provenance = {}, []
    metadata = {r["recording_id"]: r for r in audit["records"]}
    with zipfile.ZipFile(audit["archive"]) as archive:
        for rid in sorted({r["recording_id"] for r in cases if r["dataset"] == "BUT_QDB"}):
            selected = sorted(
                (r for r in cases if r["dataset"] == "BUT_QDB" and r["recording_id"] == rid),
                key=lambda r: r["start_sample"],
            )
            # DEFLATE requires decompressing intervening bytes; never retain the whole recording.
            position = 0
            with archive.open(metadata[rid]["dat_member"]) as stream:
                for row in selected:
                    target = int(row["start_sample"]) * 2
                    while position < target:
                        chunk = stream.read(min(1024 * 1024, target - position))
                        require(bool(chunk), "Truncated QDB waveform before selected interval")
                        position += len(chunk)
                    data = stream.read(20000)
                    require(len(data) == 20000, "Truncated QDB 10-second interval")
                    position += len(data)
                    digital = np.frombuffer(data, dtype="<i2")
                    require(not (digital == -32768).any(), "Unexpected missing sample in native panel")
                    header = headers[rid]
                    require(header["units"] == "uV", "Unexpected native amplitude unit")
                    raw = (digital.astype(float) - header["baseline"]) / header["gain"] * 0.001
                    values[row["audit_case_id"]] = raw
                    provenance.append(
                        {
                            "audit_case_id": row["audit_case_id"],
                            "record_id": rid,
                            "start_sample": int(row["start_sample"]),
                            "samples": 10000,
                            "selected_digital_bytes_sha256": hashlib.sha256(data).hexdigest(),
                            "physical_mv_sha256": array_hash(raw),
                            "source_member": metadata[rid]["dat_member"],
                            "source_member_published_sha256": metadata[rid]["expected_dat_sha256"],
                            "member_hash_rechecked_now": False,
                        }
                    )
            print(f"Review waveform slices read: QDB {rid} ({len(selected)} panels)", flush=True)
    return values, provenance


def stress_waveforms(cases, step2, predictions):
    values, peaks, provenance = {}, {}, []
    meta = {s["segment_id"]: s for s in step2["segments"]}
    excerpts = {(e["segment_id"], e["noise_type"]): e for e in step2["noise_excerpts"]}
    with np.load(REPORTS / "step2-noise-stress-input-cache.npz") as inputs:
        for row in cases:
            if row["dataset"] != "MIT_BIH_NSTDB":
                continue
            sid, noise, case_id = row["segment_id"], row["noise_type"], row["audit_case_id"]
            original = inputs[sid]
            require(
                array_hash(original) == meta[sid]["original_waveform_sha256"], "Original waveform changed"
            )
            excerpt = excerpts[(sid, noise)]
            n = inputs["noise_" + noise][excerpt["noise_start_sample"] : excerpt["noise_end_sample"]].astype(
                float
            )
            # Exact cached Step-2 RMS formula, only for these eight review panels.
            mixed = original + float(np.std(original)) * 10 ** (6 / 20) * ((n - n.mean()) / float(np.std(n)))
            cached = predictions[(sid, noise)]
            require(
                array_hash(mixed) == cached["input_waveform_sha256"],
                "Reconstructed review waveform differs from Step 2",
            )
            fs, index = row["sampling_rate"], int(row["window_index"])
            start, end = int(index * 10 * fs), int((index + 1) * 10 * fs)
            values[case_id] = mixed[start:end]
            local_peaks = {}
            for output_key, source_key in (
                ("reference_seconds", "reference_full_segment"),
                ("application_detected_seconds", "detected_full_segment"),
            ):
                a = np.asarray(cached["rpeak"][source_key])
                local_peaks[output_key] = ((a[(a >= start) & (a < end)] - start) / fs).tolist()
            peaks[case_id] = local_peaks
            provenance.append(
                {
                    "audit_case_id": case_id,
                    "segment_id": sid,
                    "record_id": row["record_id"],
                    "noise_type": noise,
                    "snr_db": -6,
                    "window_index": index,
                    "full_30s_waveform_sha256": array_hash(mixed),
                    "matches_step2_waveform_hash": True,
                    "samples": end - start,
                    "physical_mv_sha256": array_hash(values[case_id]),
                }
            )
    return values, peaks, provenance


def peak_overlay(peaks):
    # These coordinates match the fixed matplotlib axes below; never modify raw signal PNGs.
    parts = [
        '<svg viewBox="0 0 1920 360" style="position:absolute;inset:0;width:100%;height:100%" aria-label="cached beat locations">'
    ]
    for key, color, dash in (
        ("reference_seconds", "#18854c", "4,4"),
        ("application_detected_seconds", "#cc692a", "2,4"),
    ):
        for t in peaks.get(key, []):
            x = (0.055 + 0.93 * t / 10) * 1920
            parts.append(
                f'<line x1="{x:.2f}" x2="{x:.2f}" y1="50.4" y2="288" stroke="{color}" stroke-width="1.4" stroke-dasharray="{dash}"/>'
            )
    parts.append("</svg>")
    return "".join(parts)


def waveform_spectral_diagnostics():
    """Inspect 24 already-saved review arrays; never feed these diagnostics to a model."""
    from scipy import signal

    from app.quality.spectral import band_power

    key = pd.read_csv(
        REPORTS / "step4-review-answer-key.csv", dtype={"subject_id": str}, float_precision="round_trip"
    )
    rows = []
    with np.load(REPORTS / "step4-review-packet/answer-key-waveforms.npz") as arrays:
        for _, row in key.iterrows():
            raw, fs = arrays[row.audit_case_id], row.sampling_rate
            f, power = signal.welch(
                raw,
                fs=fs,
                window="hann",
                nperseg=round(4 * fs),
                noverlap=round(2 * fs),
                detrend="constant",
                scaling="density",
            )
            total = band_power(f, power, 0, 100)
            relevant = band_power(f, power, 0, 62.5)
            checks = {
                "baseline_wander_ratio": band_power(f, power, 0, 0.5) / total,
                "spectral_sqi": band_power(f, power, 5, 20) / relevant,
                "powerline_ratio": band_power(f, power, 49, 51) / total,
            }
            error = max(abs(checks[name] - row[name]) for name in checks)
            require(error < 1e-12, "Review waveform spectrum differs from original cached SQIs")
            keep = (f >= 0.5) & (f <= 100)
            top = np.argsort(power[keep], kind="stable")[-3:][::-1]
            rows.append(
                {
                    "audit_case_id": row.audit_case_id,
                    "dataset": row.dataset,
                    "subject_id": row.subject_id,
                    "native_class": row.quality_class,
                    "sampling_rate": fs,
                    "dominant_bin_hz_0p5_to_100": f[keep][top[0]],
                    "top_three_bins_hz": json.dumps(f[keep][top].tolist()),
                    "fraction_15p5_to_16p5_hz": band_power(f, power, 15.5, 16.5) / total,
                    "fraction_49_to_51_hz": checks["powerline_ratio"],
                    "power_0_to_100_mv_squared": total,
                    "cached_spectral_ratio_max_error": error,
                    "scope": "One selected review case, no population prevalence or causal inference",
                }
            )
    frame = pd.DataFrame(rows)
    write_csv("step4-qdb-review-spectral-diagnostics.csv", frame)
    return {
        "review_cases": len(frame),
        "no_primary_feature_values_changed": True,
        "cached_spectral_ratio_max_error": frame.cached_spectral_ratio_max_error.max(),
        "class3_selected_case_spectra": frame[frame.native_class == 3].to_dict("records"),
    }


def build_packet(native, stress, pairs, audit, headers, step2, predictions):
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    folder = REPORTS / "step4-review-packet"
    folder.mkdir(exist_ok=False)
    (folder / "blinded").mkdir()
    cases = packet_cases(native, stress, pairs)
    native_values, native_provenance = native_waveforms(cases, audit, headers)
    stress_values, peaks, stress_provenance = stress_waveforms(cases, step2, predictions)
    values = native_values | stress_values
    manifest, keys, blind_cards, answer_cards = [], [], [], []
    css = "body{font:16px system-ui;max-width:1500px;margin:30px auto;padding:0 20px;color:#172334}article{margin:28px 0;padding:18px;border:1px solid #ccd4dd;border-radius:9px;break-inside:avoid}img{width:100%;height:auto;display:block}p{line-height:1.5}.plot{position:relative}h1{font-size:28px}small{color:#435368}"
    for row in cases:
        case_id = row["audit_case_id"]
        raw, fs = values[case_id], row["sampling_rate"]
        require(len(raw) == 10 * fs and np.isfinite(raw).all(), "Invalid panel waveform")
        figure = plt.figure(figsize=(16, 3), dpi=120)
        axes = figure.add_axes((0.055, 0.20, 0.93, 0.66))
        axes.plot(np.arange(len(raw)) / fs, raw, color="#172334", linewidth=0.65)
        axes.set(xlim=(0, 10), xlabel="Time (seconds)", ylabel="ECG (mV)", title=case_id)
        axes.set_xticks(np.arange(0, 10.1, 1))
        axes.grid(alpha=0.22)
        # Individual y limits, visible mV ticks; no amplitude normalization or resampling.
        filename = f"blinded/{case_id}.png"
        figure.savefig(
            folder / filename, metadata={"Title": case_id, "Description": "10-second ECG audit segment"}
        )
        plt.close(figure)
        manifest.append(
            {
                "audit_case_id": case_id,
                "waveform": f"step4-review-packet/{filename}",
                "qrs_identifiability_response": "",
                "morphology_interpretability_response": "",
                "reviewer_notes": "",
            }
        )
        if row["dataset"] == "BUT_QDB":
            source_text = f"BUT-QDB · subject {row['subject_id']} · record {row['recording_id']} · sample {row['start_sample']} · native consensus Class {row['quality_class']}"
            objective = "Reference beat annotations and detector timestamps are not retained for this native window; no detector was rerun."
        else:
            source_text = f"Step-2 stress example — no expert QDB quality label. Record {row['record_id']} · subject {row['subject_id']} · {row['noise_type']} −6 dB · {row['segment_id']} window {int(row['window_index'])}"
            objective = f"Application detector: TP {row['tp']}, FP {row['fp']}, FN {row['fn']}; sensitivity {row['sensitivity']:.3f}, PPV {row['ppv']:.3f}, F1 {row['f1']:.3f}; original matched-window F1 {row['f1_original']:.3f}. Green: reference; orange: cached application peaks. The outer 0.25 s at each end is excluded from scoring."
        sqi = " · ".join(
            f"{f}={row[f]:.4g}"
            for f in (
                "baseline_wander_ratio",
                "detector_agreement_sqi",
                "spectral_sqi",
                "template_correlation_mean",
                "template_correlation_median",
            )
        )
        prediction = f"Frozen QDB prediction: Class {row['qdb_class']}; P1={row['p1']:.4g}, P2={row['p2']:.4g}, P3={row['p3']:.4g}."
        blind_cards.append(
            f'<article><img src="{filename}" alt="{case_id} raw ECG"><p>QRS: A / B / C &nbsp; Morphology: A / B / C</p><p>Notes: __________________________________</p></article>'
        )
        answer_cards.append(
            f'<article><p>{html.escape(source_text)}</p><div class="plot"><img src="{filename}" alt="{case_id} raw ECG">{peak_overlay(peaks.get(case_id, {}))}</div><p>{html.escape(prediction)}</p><p>{html.escape(objective)}</p><small>{html.escape(sqi)}</small></article>'
        )
        keys.append(
            {k: v for k, v in row.items() if k not in ("selection_hash",)}
            | {
                "waveform": f"step4-review-packet/{filename}",
                "reference_seconds": json.dumps(peaks.get(case_id, {}).get("reference_seconds", [])),
                "application_detected_seconds": json.dumps(
                    peaks.get(case_id, {}).get("application_detected_seconds", [])
                ),
                "source_notice": source_text,
                "physical_mv_sha256": array_hash(raw),
            }
        )
    intro = f"<h1>Blinded ECG audit — 24 cases</h1><p>{QUESTION}</p><p>A. Yes, reliably identifiable &nbsp; B. Partially / uncertain &nbsp; C. No, not reliably identifiable</p><p>{MORPHOLOGY}</p><p>A. Yes &nbsp; B. Degraded &nbsp; C. Not interpretable</p><p>Proposed audit categories only, not the official BUT-QDB protocol. No review has been performed. Responses must not automatically become training labels. Use mV ticks: vertical limits vary by case.</p>"
    for name, heading, cards in (
        ("index.html", intro, blind_cards),
        (
            "answer-key.html",
            "<h1>ECG audit answer key — keep separate from reviewers</h1><p>Raw plots are the same 24 cases as the blinded packet. Model outputs, native labels, source identity and available cached beat timestamps are disclosed here.</p>",
            answer_cards,
        ),
    ):
        with (folder / name).open("x", encoding="utf-8") as f:
            f.write(
                '<!doctype html><html lang="en"><meta charset="utf-8"><title>Step 4 ECG audit</title><style>'
                + css
                + "</style><body>"
                + heading
                + "".join(cards)
                + "</body></html>"
            )
    write_csv("step4-review-manifest.csv", pd.DataFrame(manifest))
    write_csv("step4-review-answer-key.csv", pd.DataFrame(keys))
    # NPZ is answer-key material, outside blinded/, with per-case raw arrays for reproducibility.
    with (folder / "answer-key-waveforms.npz").open("xb") as f:
        np.savez_compressed(f, **values)
    spectral_diagnostics = waveform_spectral_diagnostics()
    result = {
        "cases": len(cases),
        "png_files": len(list((folder / "blinded").glob("*.png"))),
        "native_cases": len(native_values),
        "native_c3_subjects": 7,
        "stress_cases": len(stress_values),
        "stress_subjects": len({r["subject_id"] for r in cases if r["dataset"] != "BUT_QDB"}),
        "blinded_fields": list(manifest[0]),
        "blinded_index": "step4-review-packet/index.html",
        "answer_key_index": "step4-review-packet/answer-key.html",
        "review_performed": False,
        "spectral_diagnostics": spectral_diagnostics,
        "native_selected_seconds": len(native_values) * 10,
        "stress_30s_waveforms_reconstructed_for_review_only": len(stress_values),
        "waveform_provenance": native_provenance + stress_provenance,
        "blinding_limit": "Signal appearance and acquisition texture may reveal source; metadata, native labels, model outputs, beats and noise condition are removed from the primary packet. Keep the separate answer key away from reviewers.",
    }
    (folder / "provenance.json").write_text(
        json.dumps(clean(result), indent=2, allow_nan=False) + "\n", encoding="utf-8"
    )
    return result
