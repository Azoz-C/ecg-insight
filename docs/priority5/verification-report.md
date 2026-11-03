# Priority 5 verification report

## Automated checks

- Priority 1–4 focused backend regression: `pytest -q tests/test_measurement_validity.py tests/test_priority2r_phase3.py tests/test_delineation.py tests/test_delineation_api.py tests/test_provider.py tests/test_api.py tests/test_processing.py`: **138 passed**, four warnings. This run covered the additive API integration while implementation was underway; the protected processing, assistant, and detector sources were not modified.
- Priority 5 engine/API and offline research: `pytest -q tests/test_priority5_evidence.py tests/test_priority5_research.py`: **12 passed**, two dependency deprecation warnings. Controlled inputs check ratios, sample alignment, gap/interpolation exclusions, unsupported and short inputs, clipping/flatline localization, JSON numerical behavior, query boundaries, revision/legacy provenance, and unchanged stored files, measurements and beats after GET. These are engineering checks, not clinical evidence.
- Existing quality suites with the initial Priority 5 tests: **49 passed**, two dependency deprecation warnings. Subsequent new test additions passed in the 12-test run above.
- Ruff on the new backend/research code, changed API file, and new tests: **passed**. Frontend `npm run typecheck` and `npm run lint`: **passed**.
- Browser: `playwright test tests/quality-evidence.spec.ts tests/workspace.spec.ts tests/delineation.spec.ts`: **13 passed** using local services and `AI_PROVIDER=none`. This covers the waveform, experimental PQRST overlay, report, workspace, history, assistant fallback, quality panel and sample-aligned evidence fixture. The targeted evidence spec was rerun after expanded channel/revision checks; the expanded two-test run passed.
- `git diff --check`: **passed** (Git emitted line-ending conversion notices only).

Starting and final SHA-256 values for `processing/validity.py`, `qualified.py`, `pipeline.py`, `peaks.py`, `beats.py`, `delineation.py` and `ai/context.py` match the audit's freeze. No frozen scientific evidence was modified. No external LLM call was made.

## Boundaries

The browser tests use synthetic/demo records and route fixtures. They verify application behavior, not physiological accuracy or population validity. A research experiment reused previously exposed data; it is not a fresh independent test. Manual prospective clinical assessment and independent validation were not performed. The absence of automatic baseline/mains artifact labels and motion-cause attribution reflects insufficient threshold/causal evidence, not proof of clean recordings. Extremely long full-recording requests can exceed the explicit limit; the UI reports unavailable and the API supports smaller regions.
