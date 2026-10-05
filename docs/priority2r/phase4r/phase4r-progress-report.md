# Phase 4R Progress Report — Superseded

This checkpoint is superseded by the final report at `backend/research/results/priority2r/phase4r/phase4r-report.md`.

The v6 exposed INCART engineering run is technically complete: 75/75 records and 900/900 record-leads verify, with no failed records, unresolved staging entries, quarantine entries, or orphan workers. The final classification is **MEMORY ROOT CAUSE / REMEDIATION UNRESOLVED** because runner-parent RSS increased with the memory-sampling cadence and exceeded the declared 512 MiB reserve. The new execution lock was not created. INCART remains debug-only; SVDB remains reserved and untouched.

The final report contains sections A–S, memory analysis, regression results, protected-hash reconciliation, and the release-gate decision. Do not use the earlier checkpoint counts as the final run state.
