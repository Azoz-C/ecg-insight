# Phase 6D-B verification report

**Verification date:** 2026-11-05.
**Baseline:** `d8cc0160e13ae74a5da99fc1b66f597b96f9fce8` on `codex/priority6-phase6da`.
**Branch:** `codex/priority6-phase6db`.
**Scope:** synthetic workflow/gate utilities and preparation documents only.

## Completed work

- Finalized an ISP v2 author inquiry from public documentation; recorded public author email provenance. The draft is `NOT_SENT`.
- Added machine-readable author-response, evidence, custody verification, review-form, and scientific approval registers.
- Added `backend/research/priority6db/gate_checker.py`, which checks required evidence status, file containment, SHA-256, approval role/decision/date, separate authority-verifier evidence, and G1→G2→G3 prerequisites. The checker never grants authorization.
- Added `backend/research/priority6db/review_workflow.py`, a synthetic-safe completeness checker for blinded distinct reviewers, disagreement, explicit adjudication, and same-beat P/T requirements. It always returns `qualified_reference: false`.
- Added focused synthetic tests and prepared the custody, expert review, source-grid/acquisition, and scientific approval runbooks.
- No dependency, production, frontend, assistant, dataset partition, or historical report was changed.

## Tests and tools

With `AI_PROVIDER=none`, existing backend `.venv` (Python 3.14.4), and no dependency installation:

| Check | Result |
|---|---|
| `pytest tests/test_priority6db_gate_checker.py tests/test_priority6db_review_workflow.py tests/test_priority6da_reference_contract.py tests/test_priority6b_reference.py tests/test_measurement_validity.py` | **64 passed, 0 failed** |
| Ruff on new research modules and tests | **Passed** |
| `uv lock --check --offline` | **Passed**; 74 packages resolved, lock unchanged |
| JSON parsing | **8 JSON files valid** (includes generated gate snapshot and schemas) |
| New-document local Markdown links | **All resolved** |
| Gate-checker current evidence register | **G1 BLOCKED, G2 BLOCKED, G3 BLOCKED**; exit code 2 is expected fail-closed behavior |
| `git diff --check` | **Passed** before commit |

Four warnings occurred in the focused tests: two existing Starlette/httpx deprecations and two NumPy runtime warnings from the existing nonfinite-measurement fixtures. They did not fail tests. Synthetic workflow checks do not establish clinical accuracy or reviewer qualification.

Installed environment observed: NeuroKit2 0.3.0, WFDB 4.3.1, NumPy 2.5.3, SciPy 1.18.1, pytest 9.1.1. `backend/pyproject.toml` and `backend/uv.lock` retain their Phase 6D-A SHA-256 values.

## Hash and preservation results

The Phase 6D-A [`source-integrity.json`](../phase6da/source-integrity.json) was rechecked. All 12 listed protected production files, Phase 6C frozen artifacts/results, and dependency files matched their recorded SHA-256 hashes, including:

- `backend/app/main.py`: `2113a523228d72dd66ededc412f312ee11e7a3cc93f5f5e0108ba9eaad463357`
- `backend/app/processing/delineation.py`: `0a118cde853aab69806cab8369766a0d5fb488b055bad1928992d24607381a5f`
- `backend/app/processing/peaks.py`: `85893060fa59dc4f8747c946068dc7d1367c06b8ee6a6137595cbfd76873a987`
- `backend/app/processing/validity.py`: `7422f56fd17d6a3c85bfb51db5a7847c6add23fb08c48139e4949a9199ee98db`
- `backend/app/processing/qualified.py`: `f6a5daedf2f6139e2c35292617d8e59937f7f5bace9d4b9911dda56d4207a3fc`
- Phase 6C-R2 freeze: `ab0c002ec59e7305b7f1ebe2e217791207a3e40198eaa06a466f7dd8705ef66e`; aggregate results: `935dde5f0cb4ad92c215c9b2906b1de2e3c7fcfc2ed2d78f93a736bc481ef4f7`

The complete hash inventory is [`phase6db-integrity.json`](phase6db-integrity.json). Git diff from the Phase 6D-A baseline showed no changes in Phase 6A–6D-A reports, production code, dependencies, or frontend. The separate user-owned viewer file still hashes to `c3c97a0ec71e0a2a9ca93d0e8107ffd01eb953cebb7090385e4e7a34ed0be8b9` in its original worktree and was not staged or modified.

## Dataset, contact, and custody boundary

Public metadata only was inspected from the [official ISP v2 Zenodo record](https://zenodo.org/records/14679837), its API, the [v1 record](https://zenodo.org/records/11472366), and the [arXiv article](https://arxiv.org/html/2406.02711). The Zenodo API identified the published release metadata and CC BY-ND 4.0; the paper lists author emails but no corresponding author. Microsoft documentation was used for SACL-based file auditing, and Creative Commons legal materials were reviewed for the ND restriction and rights caveats.

No ISP archive was downloaded or opened, no patient-level data were inspected, no reserved LUDB record was accessed, no new scoring was run, and no email was sent. The new gate snapshot blocks all three gates. It does not establish OS-level isolation. Dataset custody remains absent; expert review and independent scoring remain unauthorized.
