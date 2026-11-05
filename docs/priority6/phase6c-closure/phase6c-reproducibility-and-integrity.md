# Phase 6C reproducibility and integrity record

## Repository identity and preservation

Closure work is isolated on branch **codex/priority6-phase6c-closure**, based directly on the Phase 6C-R follow-up HEAD **c6a49f93e266f566db6f9bba52e898226f4730af**. The Phase 6C-R v2 freeze records its research base as **0ac287d02fc9a405e9d909586fcdb6bca1dd1cad**. The closure branch was not based on the earlier Phase 6C-only commit. The branch was clean when created.

The original user worktree remains on its existing branch with a user-owned modification to frontend/components/ecg/ecg-viewer.tsx and pre-existing untracked Phase 6B files. Its viewer hash is **c3c97a0ec71e0a2a9ca93d0e8107ffd01eb953cebb7090385e4e7a34ed0be8b9**. Closure work did not edit, stage or commit that tree. No branch or worktree was deleted or rewritten. Relevant local refs at audit time were: phase6a and phase6b at 314447a02faac5b0686767bb6400d23f5ce48948; phase6b-finalization at de5254b50f0064c4a838e8eb09b8a3fd0e1d78da; phase6br at 48fa1e82ef681ae2ec738cbb3117c1bec9eb2b9e; phase6c at 09aeb76f8445cb5a84121667bc4941442dcb7f31; phase6cr at 0ac287d02fc9a405e9d909586fcdb6bca1dd1cad; and phase6cr2/this closure branch at c6a49f93e266f566db6f9bba52e898226f4730af. The original worktree is the only pre-existing dirty repository tree: its viewer is modified and the Phase 6B research package, two Phase 6B test files and Phase 6B reports are untracked there. The preserved worktree inventory also includes the detached Priority 5 verification worktree at f8ea17bbc10ed3dc6b23e019a08eadf0d62c19fd, the Phase 6B clean verification worktree at de5254b50f0064c4a838e8eb09b8a3fd0e1d78da, and the Phase 6C clean verification worktree at 09aeb76f8445cb5a84121667bc4941442dcb7f31.

## Frozen evidence identities

SHA-256 values were recomputed from the current files:

| Historical comparison | Freeze SHA-256 | Aggregate SHA-256 |
|---|---|---|
| Phase 6C original | 2fdd80e05d9c36a976afaa9fcd278186eb184423fc3a1719f648caa70d463823 | fdfd1ad09fbbbdd245cf45bb8a30be9de51ed872930093bf2c44d6e3727703cb |
| Phase 6C-R v1 | 335188e29b9af824954e08cf70fc7c5f512f9cf05f230c4b67b8e0e52967a5ec | c23e46dc5f6bfdf32a8ad288b2ea7510765f2b6fdd9e228233b83723071c3815 |
| Phase 6C-R follow-up v2 | ab0c002ec59e7305b7f1ebe2e217791207a3e40198eaa06a466f7dd8705ef66e | 935dde5f0cb4ad92c215c9b2906b1de2e3c7fcfc2ed2d78f93a736bc481ef4f7 |

All three historical freeze and result files remain separately tracked. The v2 result embeds the matching freeze digest. Closure did not regenerate or alter any historical result.

A direct byte-hash audit compared each freeze source_sha256 entry with the current working file: **25/25** Phase 6C, **29/29** Phase 6C-R v1 and **34/34** v2 source/configuration entries matched. The v2 set includes production processing files, research candidates, evaluator, tests, dependency files, protocol and development-manifest identities. This verifies those source/configuration bytes; it does not reopen or reverify ECG records.

## Protected production identities

These hashes match the v2 freeze:

| File | SHA-256 |
|---|---|
| backend/app/processing/delineation.py | 0a118cde853aab69806cab8369766a0d5fb488b055bad1928992d24607381a5f |
| backend/app/processing/peaks.py | 85893060fa59dc4f8747c946068dc7d1367c06b8ee6a6137595cbfd76873a987 |
| backend/app/processing/validity.py | 7422f56fd17d6a3c85bfb51db5a7847c6add23fb08c48139e4949a9199ee98db |
| backend/app/processing/qualified.py | f6a5daedf2f6139e2c35292617d8e59937f7f5bace9d4b9911dda56d4207a3fc |
| backend/uv.lock | c16366a4446ca580d9b601c8e6efebb031d9f6d777df7f0353ba876d08d6e5da |

The API route still passes method dwt_cwt_onset. No application, detector, validity, preprocessing/filter, interval formula, API, assistant, frontend or NeuroKit2 installation change is part of closure.

## Focused integration verification

- **Pytest:** 224 passed, zero failed, four warnings in 73.05 seconds. The focused suite covered Phase 6C-R2 full-beat QRS and evaluator isolation; Phase 6C-R QRS/P/T v1/v2 and association diagnostics; Phase 6C guards, disagreement and evaluator; Phase 6B parser/reference matching; Phase 6B-R structural association; measurement validity; and production delineation contracts.
- Warnings: Starlette/httpx deprecation, AnyIO BlockingPortal deprecation, and two expected NumPy warnings in existing positive/negative-infinity validity fixtures.
- The first test-launch attempt used an incorrect relative path to the reused Python environment and stopped before pytest launched. It was corrected to the established virtual environment; the actual test run completed successfully.
- **Ruff:** passed on the Phase 6C/6C-R research packages and focused tests.
- **Offline lock check:** uv lock --check --offline passed, resolving 74 packages with Python 3.14.4; no dependency changes were made.
- **AI/provider mode:** AI_PROVIDER=none. The tests did not invoke any external model provider.
- **Dataset scope:** no LUDB development scoring, acquisition, reserved partition access or waveform/annotation reading was performed for closure.
- No frontend tests were needed because frontend code was not changed.

Tests ran from this clean source worktree while reusing the already-installed virtual environment at the original workspace. This establishes focused code reproducibility under the documented environment, not a fully isolated dependency rebuild.

## Line endings and exact bytes

The historical Phase 6C-R report requests core.autocrlf=false for exact source-byte freezes. The closure worktree reports **core.autocrlf=true**. Despite that setting, all 88 source/configuration file bytes currently match the three recorded source freezes, and each frozen JSON result hash matches. Do not change the user's Git configuration as part of closure. For future exact-byte reproduction, use the documented core.autocrlf=false setting and compare both Git blob identity and working-file SHA-256; line-ending conversion can otherwise change file-byte hashes without changing intended source content.

## Evaluator behavior and limits

Source inspection and focused synthetic tests verify that the follow-up evaluator finalizes reference eligibility before optional candidates, keeps baseline and other successful candidate outputs when one optional stage fails, records candidate failures separately, retains unknown reference denominators after parser failure, counts reason-only audit entries, rejects mismatched lead/beat identities, and writes only aggregate results. The frozen 36 record-lead run had no stage failures. These behaviors protect accounting; they do not establish reference correctness or accuracy.

The absent optional quality-model files were butqdb-sqi-v2-research.json and challenge2017-noise-sqi-v1.json; their null state was part of the pre-run freeze and the existing fallback was used. No replacement model was installed or promoted.
