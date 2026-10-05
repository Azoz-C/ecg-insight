# New-patient annotation pilot: qualification and handoff

## Purpose and current boundary

This is the first direct-QRS development annotation cohort. Its target is 400 original ten-second windows from 20 patients who were not in the project's documented exposure ledger at enrollment. No source quality label is accepted as a new QRS-readability response. Only real independent reviewer responses can supply those labels.

The fixed [patient reservations](cohort-reservations.json) were generated from the publisher's record inventory before acquisition of the new waveform or annotation files. Development patients become development-exposed during preparation and can never subsequently count as untouched calibration or final patients. The pre-existing exposure ledger is preserved as the enrollment baseline. The reservation checks enforce this subsequent restriction, including all related recordings and leads.

## Identity, source and alignment

- Dataset: LTSTDB version 1.0.0, downloaded directly from PhysioNet. Each complete `.hea`, `.sta`, and `.atr` file must match the publisher's SHA-256 listing. The inventory and its checksum are retained.
- The publisher identifies related recordings by the same three-digit patient code; only their final record digit differs. All related recordings are assigned to one role. The lexically first recording and channel zero are used for this development pilot. Lead names, sampling frequency, gain, baseline and recording length come from the corresponding verified WFDB header. [Official database description](https://archive.physionet.org/physiobank/database/ltstdb/).
- Original 250 Hz waveform bytes are retrieved using HTTP byte ranges. The response must confirm the exact requested byte boundaries and the total recording size implied by the header. Retained ranges have their own local SHA-256, source URL, acquisition time and response metadata. Intervals are half-open integer sample ranges `[start, end)`, exactly 2,500 samples long. No filtering, normalization, resampling or imputation is applied. Every exported window is independently decoded with WFDB and checked for numerical parity using the original header gain and baseline; missing ADC samples remain missing.
- Published source-record aliases found in the headers are recorded in `qualification.json`. These include related excerpts from the European ST-T database and the initial LTST collection. They must remain linked to the same participant and cannot later provide independent evaluation. These databases are not additional datasets in this project's original exposure ledger. Identity across unrelated public datasets cannot be established merely from distinct dataset names.
- Patient qualification is based on publisher identity documentation and the project's recorded prior exposure, not a claim that these public recordings have never been seen by anyone. No direct participant identifiers are included in reviewer bundles.

## Prespecified sampling

**Acquisition amendment, 2026-09-16:** full-record transfers stalled before returning waveform samples. The preparation method was changed to exact byte-range acquisition. Patient assignments, sample selection rules and seed were unchanged. Publisher full-DAT hashes are retained as source identifiers, **not represented as independently verified full-file hashes**. Per-range integrity and WFDB decoder parity apply only to acquired bytes. Reproduction requires the retained ranges or the original versioned source.

Per patient, request four uniformly sampled windows, six windows inside source URD intervals, four crossing source URD boundaries, four centered on source non-normal beat annotations, and two relatively low-amplitude windows. The latter are the lowest peak-to-peak nonconstant finite signals among 40 uniformly proposed candidates that do not overlap prior selections. This is a sampling rule, not a validity rejection threshold.

All selections are deterministic from the stored seed and use no model output. Windows from one patient cannot overlap. If a stratum has too few usable nonoverlapping candidates, the shortage is recorded and filled with uniform time sampling; it is never reported as achieved artifact or rhythm support. Exact duplicate waveforms fail qualification. Original source annotation meanings remain separate from the new target. Reviewers must establish whether the intended difficult categories and both readability classes are actually represented.

This difficulty-enriched development sample cannot estimate application prevalence or independently demonstrate the 95%/70% research targets. Calibration and final patients are reserved, but their waveforms are not acquired by this preparation command. Twenty additional final patients in a second acquisition domain remain an external collection requirement.

## Files and reviewer handoff

Outputs are under `backend/research/step8-output/annotation-pilot-v1/`:

- `qualification.json`: custodian evidence, hashes, source aliases, achieved sampling strata and shortages.
- `case-rows.json` and `source-windows.npz`: source-linked window manifest and original waveforms.
- `packet/R1.zip` and `packet/R2.zip`: separate blinded offline review interfaces. Give each reviewer only their respective ZIP. The raw waveforms are embedded; no model output, source quality label, predicted beat marker or identity is embedded.
- `packet/custodian/manifest.json`: private anonymous-to-source mapping.
- `packet/custodian/raw-windows.npz`: original waveforms keyed by anonymous case ID, for later feature extraction after review.
- `packet/custodian/reviewer-registry.template.json`: blank reviewer assignments. Person IDs, qualifications and independent-review agreement must come from actual reviewers; do not mark unverified credentials as verified.
- `readiness.json`: generated readiness and blinding audit results. Zero responses means annotation and fitting remain blocked.

Two qualified reviewers independently annotate every case. A distinct qualified third reviewer adjudicates disagreements. Keep diagnostic packet responses separate: its eight historical cases count as zero toward this new-patient pilot.

## Reproduction

Run from `backend` using `.venv/Scripts/python.exe`:

```powershell
.venv/Scripts/python.exe -m research.step8.ltstdb_pilot reserve --output research/step8-output/annotation-pilot-v1
.venv/Scripts/python.exe -m research.step8.ltstdb_pilot acquire --output research/step8-output/annotation-pilot-v1
.venv/Scripts/python.exe -m research.step8.ltstdb_pilot build --output research/step8-output/annotation-pilot-v1
```

Reservation and packet creation are exclusive. Acquisition may resume: existing completed files are verified and retained. Never delete or change the reservation to create an apparently fresh study. A failed or deficient collection requires a documented amendment, preserving the original allocations and exposures.
