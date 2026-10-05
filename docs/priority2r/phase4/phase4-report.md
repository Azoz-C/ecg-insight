# Priority #2R Phase 4: one-shot INCART external validation

**Final evidence classification: `PHASE 4 INVALIDATED`.** The frozen validation runner raised `MemoryError` while processing INCART record I15. The precise line or allocation that exhausted memory was not established. The runner and its remaining worker processes were stopped. The required 75-record/900-record-lead comparison, patient-cluster bootstrap, changed-decision audit, boundary classification, and figures cannot be completed or interpreted from this run. No sensitivity, PPV, or F1 estimate or confidence interval is reported.

**Next state: do not promote C03.** INCART is permanently `EXTERNAL VALIDATION — NOW EXPOSED` for C03 and descendants. A corrected runner or candidate requires a new development/lock cycle and a new untouched validation dataset. The reserved SVDB was not accessed in this task.

## Prevalidation integrity

The previous gate's decision was `LOCK C03`. All 41 second-lock artifacts matched their manifest. The locked C03 configuration SHA-256 was `97bbdc8282e04ec10ce42583ba19b788f3bd039a5db574fad57ea76ec26d734a`; installed WFDB XQRS 4.3.1 `qrs.py` was `ea01fb189275a636a39d139d3c3dbe6e21a36d606f84987b7a2f5c5fd035284a`; the frozen evaluator was `dffac7203c696a9875e0b48753b9d37925b4136282e147b0b0cc2d77b5c21e49`. The project-history contamination search found no prior outcome-bearing INCART use.

The Phase-4 protocol was sealed **before data acquisition or scoring**, SHA-256 `bd4d3e49feaf02bf25f45c4b3390a3820bc1a14d8aa1b11e33470707d41c0f77`. The execution source was separately frozen before scoring, manifest SHA-256 `e5148a60efc4bc9e3b8d1f97d68b8febe9ffe69e0b2c2156861c98830d15c63e`. Ten prevalidation tests passed; two postvalidation checks were appropriately skipped at that point. Ruff passed.

## Official dataset provenance

[PhysioNet INCART v1.0.0](https://physionet.org/content/incartdb/1.0.0/) supplied all 229 locally used official files. Every file was hashed and made read-only. The local manifest SHA-256 is `ef583fab3b42442eb9ebae2c467a0672e75c55aff8c03317b47fe21a7229ff60`. The official headers verify 75 half-hour recordings, 12 stored leads per record, 257 Hz, positive per-lead calibration gains, and exactly 32 source-patient IDs. The header mapping agrees with the official `files-patients-diagnoses.txt` mapping. Each raw gain token omits `/mV`; the versioned dataset description defines ADC units per mV, and WFDB resolves physical units as mV. The case spelling of AVR/AVL/AVF and this unit convention were recorded before scoring as non-outcome-bearing metadata clarifications. Multiple records and leads from the same patient remain correlated. The reference annotations are beat/QRS references and do not validate anatomical R-apex locations.

## Invalidation and accounting

INCART was marked exposed immediately before the first candidate score, at `2026-09-25T09:42:08.582632+00:00`. The first complete record was persisted at `2026-09-25T09:43:13.091725+00:00`. Fourteen complete record outputs (168 record-leads) were persisted before the I15 `MemoryError` and abort. The other 61 records have no complete persisted result; some may have been in progress when the workers were stopped. The partial outputs are quarantined and **were not used for inference**. An accounting CSV retains all 900 intended record-leads with an invalidated/not-persisted status and blank performance fields. The runtime-status CSV likewise retains every intended algorithm × record-lead slot. No post-hoc lead, patient, annotation, or waveform exclusions were made.

The sealed protocol's primary outcomes, Δ sensitivity and Δ PPV, are unavailable. ΔF1 is unavailable. The 10,000-replicate patient-cluster bootstrap and the secondary boundary-mechanism conclusion were not computed. The machine-readable decision records `BOUNDARY MECHANISM INCONCLUSIVE` because the one-shot matrix ended early. No Phase-4 figures were generated, since plots of partial outcomes would misrepresent independent validation.

## Post-abort integrity and reproducibility

The frozen execution source, protected backend and frontend files, and all 229 official data files still match their pre-score hashes. There was no C03, evaluator, parameter, production, API, UI, or frontend change after exposure, and no second score was attempted. The full backend run finished with **501 passed, 3 failed**. All three failures are new Phase-4 tests reading the UTF-8 exposed data-role JSON through Windows' default cp1252 decoder; they did not involve a detector rescore. The required postvalidation accounting checks could not pass because the validation matrix was deliberately stopped. Ruff and `git diff --check` passed. Frontend verification was not rerun because its protected source/config hashes were unchanged.

The reproducibility and verification JSON files preserve the protocol, dataset, execution, partial-output, and post-abort integrity hashes. The `MemoryError` cause remains unresolved within this one-shot task. Repairing the runner and scoring INCART again would violate the sealed independent-validation rule; any future implementation must be relocked and validated on a new untouched dataset.
