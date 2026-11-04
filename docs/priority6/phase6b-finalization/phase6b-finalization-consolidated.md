# Priority 6B finalization — consolidated report

This report combines the four finalization deliverables. Earlier Phase 6A, 6B and 6B-R reports are preserved separately as historical evidence.

## Contents

- [Engineering closure](#engineering-closure)

- [Artifact recovery](#artifact-recovery)

- [Git integration](#git-integration)

- [Clean-checkout verification](#clean-checkout-verification)


## Engineering closure

**Engineering integration: PHASE_6B_ENGINEERING_INTEGRATED_WITH_LIMITATIONS**

**Independent scientific evaluation: BLOCKED**

**PHASE_6C_RESTRICTED_DEVELOPMENT_READY** is supported for development-only engineering and reference investigation within the documented restrictions. It does not authorize independent measurement scoring, algorithm promotion, clinical use or clinical validation.

### Outcome and commit identity

The 15 previously untracked Phase 6B artifacts—four research files, two test modules, eight original reports and their consolidated report—were recovered verbatim in `4b1e777467452fa8e2645176adeb235f5a828f7a`. The existing Phase 6B-R work was integrated without conflict by cherry-pick `69492dcbbe12c637c68568843744f8fae5a19211`, preserving original commit `48fa1e82ef681ae2ec738cbb3117c1bec9eb2b9e`. Scoped checkout rules are in `a8f7d50000faa28c810d2b9354eac216bd5e057a`; the clean-checkout executable source was tested at this commit. The final documentation commit contains this report; obtain its exact SHA and final branch tip with `git rev-parse HEAD` in the final integration checkout. It is not possible to embed a commit's own SHA in its content without changing the commit. See [Git integration](#git-integration) for the full sequence and [artifact recovery](#artifact-recovery) for the recovered files and hashes.

All five required research modules imported from the isolated clean checkout. Its focused suite returned **84 passed and 4 warnings**; Ruff and the offline lock check passed. A bounded allowlisted development-only run reproduced the earlier aggregate SHA-256 `4683902847d067ab6e3076f0aab1b01c2eef531fa9e1569b430522a7dfed345b`. It did not run the delineator or evaluate independent accuracy. Tests used the original workspace's installed Python 3.13.14 virtual environment, not a newly installed environment, and the optional data run requires the separately held authorized development partition. The LF policy makes all 15 Phase 6B and 12 Phase 6B-R source/test/report files byte-identical to the original local working artifacts in a normal Windows checkout. Two older Phase 6A files had mixed line endings in the original workspace; their already-normalized committed blobs remain unchanged, so the old raw working-file hashes cannot be recreated from those blobs without rewriting evidence. The historic ignored-manifest/line-ending source-guard clean-checkout limitation was not changed or rerun. These caveats limit an unconditional clean-environment reproducibility claim; details and exact commands are in [clean-checkout verification](#clean-checkout-verification).

The 989 tracked and pre-existing Phase 6B working files inventoried at the beginning remained byte-identical in the original workspace. The production delineator, R detector, validity pipeline, assistant, frontend, Phase 6A/6B/6B-R reports and Priority 4/4R frozen evidence were not modified. The user-owned viewer edit remains unstaged in the original workspace. Source ZIP and development/custody manifests retained their recorded identities; reserved signals and annotations were not opened by this verification. No data archive, ECG waveform, patient-level annotation export or private partition manifest was included; a bounded scan of 35 integration text files found no common credential patterns.

### Scientific restrictions and next action

The existing `dwt_cwt_onset` implementation stays experimental. LUDB is **DEVELOPMENT_OR_DESCRIPTIVE_ONLY** for this selected pipeline because upstream NeuroKit2 used the dataset in parameter development. The provisional 160/40 record split is not an untouched independent test, its patient linkage is not independently verified, and the developer and custodian share an account. P/T same-beat reference associations remain unverified, so the research adapter withholds PR, QT and P-duration reference values. Clinically justified accuracy, coverage, precision and subgroup gates and expert approval remain outstanding. Prior failed Priority 4R gates and the original Phase 6B and Phase 6B-R classifications remain unchanged.

Proceed with **development-only reference investigation**: obtain clinical/adjudication expertise to review same-beat P/T associations using the allowlisted development data, preserve ambiguous cases as unavailable, and prospectively document and freeze any defensible reference policy before use. In parallel, investigate the conditionally recommended ISP v2 resource and its licensing, subject linkage and upstream exposure, and establish a separately authenticated custodian and tested developer-denied test access. Do not use the reserved LUDB cohort, tune on exposed test data, claim independent accuracy, or promote the method. See the preserved [Phase 6B-R handoff](../phase6br/phase6br-final-handoff.md) for the scientific rationale and prospective acceptance requirements.


## Artifact recovery

Audit date: 2026-11-04. At the start of this finalization, the original workspace was on `codex/priority6-phase6br`, HEAD `48fa1e82ef681ae2ec738cbb3117c1bec9eb2b9e`, with the pre-existing modified viewer and 15 untracked Phase 6B files. Phase 6B had not been committed; the 15 files were recovered directly from the existing local workspace, not recreated or inferred from historical reports. No recovery from backups or Git objects was necessary. Phase 6A's baseline is `314447a02faac5b0686767bb6400d23f5ce48948`. Phase 6B-R is the existing subsequent commit; retain it and its historical conclusions.

All 15 recovered files below matched the independently captured Phase 6B-R starting inventory stored outside the repository as `ecg-phase6br-before.json`. The six individually published Phase 6B implementation/test hashes in the prior [verification](../phase6b/phase6b-verification-report.md) and [development qualification](../phase6b/development-qualification-report.md) reports also agree. The prior 977-file snapshot, consisting of 962 then-tracked working files and these 15 files, was recomputed at the start of finalization: **977 matched, zero changed and zero missing**. This verifies those specific working-file bytes; it does not cover every ignored external file or imply scientific qualification. SHA-256 values below are original working-file bytes, which can differ from Git checkout representations under line-ending conversion.

### Research source and tests

| Original Phase 6B artifact | SHA-256 |
|---|---|
| `backend/research/priority6b/__init__.py` | `e0fc825725702b11381a3f410438480a2efe2ca7249d88334f0a307f21e715fe` |
| `backend/research/priority6b/acquisition.py` | `388f835d541b9e093b4969f5bac6f35fdb620d47a967431238a1afc38c4259e1` |
| `backend/research/priority6b/ludb_reference.py` | `00a6550cf7d2f22662de4d1aa55fa52d003f0596c85352a7d113f21dc98b128e` |
| `backend/research/priority6b/qualify_development.py` | `6cbf61e1ec92e270c1f3080aaedabfcbf3298a3be8eb3d6d7596a78b08d9ac37` |
| `backend/tests/test_priority6b_acquisition.py` | `68bc9c6fb18db581a33d3d7bde8e021733759abb89814ba1a6f720b5f13ae5eb` |
| `backend/tests/test_priority6b_reference.py` | `b559f92c83f566d236422d7f00e2150f3cd8b81f07f434ed320687d0cd1df325` |

### Original scientific and engineering reports

All paths in this table are under `docs/priority6/phase6b/`; the consolidated report was created after the original eight and is preserved with them. These reports are historical records. Later Phase 6B-R evidence resolved the earlier uncertainty about upstream LUDB use; do not edit the earlier statements or silently upgrade their status.

| Report | SHA-256 |
|---|---|
| `annotation-parser-report.md` | `bab052bbac2820baabc2458baaaeb944686b4269489689aec964025d1c5ece5b` |
| `dataset-acquisition-report.md` | `b86a15e82c0342591e972f2c4cd2617fb36ba5d440f8e9c3e20bc84bdc717686` |
| `dataset-provenance-and-isolation.md` | `3a1ef0912c1f8b239e9c053eca740083ba5cae42a0325d63c26346e8573a71ce` |
| `development-qualification-report.md` | `6d9b55a601915caec494d1a4c0028b87ba7eb4ea4a9d389f4e55b7d5180c5b86` |
| `partition-qualification.md` | `9822b653db9a3322c053919942c4ed64354035f20db097ccf31d48eb8bbb22ea` |
| `phase6b-consolidated-report.md` | `6ab545a17093eac0083b045da94e5a62a18ed770179240b0b50a291377be91f3` |
| `phase6b-final-handoff.md` | `c2f2e2a6242eb3e4176701ee30ac34dbfefc7de07edd9fe0d82e13f32cb029ca` |
| `phase6b-verification-report.md` | `bae9c1f19d7ca01da93cf6224818031d7b3dc2a4d213eb13e40af6c5fa295421` |
| `reference-mapping-report.md` | `f9eb802392a2fe90b0fc16022f789a6c41d1046df49f61440bb7a6f71858a1c5` |

### Scope, content and dependency review

The intended version-control payload is the 15 listed text files. The two test modules construct synthetic bytes, signals, annotations and temporary manifests; no actual waveform arrays, per-patient annotation exports, private test-partition manifest, archive or dataset file is among these paths. The code processes externally supplied data and the development runner prints aggregate diagnostics. The acquisition tool can stage a dataset if explicitly invoked, but integration testing must not run that action against the existing dataset. The development helper is a cooperating allowlist, not an independent OS access boundary.

A content scan of all 15 files for common private-key, OpenAI, GitHub, AWS and credential-assignment patterns returned **zero matches**; this is a bounded pattern check, not proof that every conceivable secret format was detected. Historical reports name the local external dataset directory for provenance; this is a filesystem path, not an access credential. No archive, reference signal, waveform, annotation export, secret or custodian manifest is part of the intended commit. Current `backend/pyproject.toml` already declares NumPy and pinned WFDB 4.3.1, along with the project's pytest/Ruff dev group; the runner requires the separately supplied authorized development dataset and existing production processing package. It accepts a caller-specified root rather than a hardcoded local username.

At the starting HEAD no Phase 6B source/test paths were tracked and there were no path conflicts with existing tracked files. The integration's exact Git sequence, resulting commit identities, clean-checkout test results and final artifact presence are documented separately in the [Git integration report](#git-integration) and [clean-checkout verification](#clean-checkout-verification). The original user-owned viewer hash remained `c3c97a0ec71e0a2a9ca93d0e8107ffd01eb953cebb7090385e4e7a34ed0be8b9` at this audit; do not include it in the recovery commit. No unrecoverable Phase 6B artifact was identified.


## Git integration

Date: 2026-11-04. The starting workspace was `codex/priority6-phase6br` at `48fa1e82ef681ae2ec738cbb3117c1bec9eb2b9e`, with an empty index, the pre-existing modified viewer, and 15 untracked Phase 6B artifacts. `codex/priority6-phase6a` and `codex/priority6-phase6b` pointed to `314447a02faac5b0686767bb6400d23f5ce48948`; local `master` and the locally recorded `origin/master` pointed to `0d5c2a5a9c659b35ed8d567bde0ede5f0f56c3ef`. The remote refs were inspected locally, not freshly fetched. The earlier detached Priority 5 worktree was left intact. The viewer's original and final SHA-256 remained `c3c97a0ec71e0a2a9ca93d0e8107ffd01eb953cebb7090385e4e7a34ed0be8b9` and was never staged.

### Integration sequence

A new branch `codex/priority6-phase6b-finalization` was created in the isolated worktree `C:/Users/ASUS/Documents/ChatGPT/ecg-insight-6b-finalization` from the verified Phase 6A baseline. The following commits form its history:

1. `314447a02faac5b0686767bb6400d23f5ce48948` — existing Phase 6A baseline.
2. `4b1e777467452fa8e2645176adeb235f5a828f7a` — recover the original 15 Phase 6B files. Each staged Git blob matched its original working-file SHA-256; no old report was rewritten.
3. `69492dcbbe12c637c68568843744f8fae5a19211` — `cherry-pick -x` of the existing Phase 6B-R commit `48fa1e82ef681ae2ec738cbb3117c1bec9eb2b9e`. Git blob comparisons show all original 6B-R paths identical. The original branch and commit remain intact. There were no conflicts and no history rewrite.
4. `a8f7d50000faa28c810d2b9354eac216bd5e057a` — add three narrowly scoped `.gitattributes` files to preserve LF checkout bytes for Priority 6 source, tests and reports despite the local Windows `core.autocrlf=true`. No existing source or scientific evidence blob was changed. Two Phase 6A files had one mixed CRLF each in the original workspace before their first commit; that historical representation was normalized in the original Git blobs and cannot be recreated from those blobs while preserving them unchanged. See [clean checkout](#clean-checkout-verification).
5. The final documentation commit adds the Phase 6B finalization reports. Its exact identity can be resolved with `git log -1 --format=%H -- docs/priority6/phase6b-finalization/phase6b-engineering-closure.md` from the final integration checkout; `git rev-parse HEAD` identifies the final branch tip. A commit cannot contain its own exact SHA without changing that SHA.

All branch names and existing worktrees were preserved. The original workspace retains its prior 15 untracked Phase 6B files and viewer edit; an additional local copy of the new artifact inventory may be present there. The integration worktree contains the recovered files as tracked history. The separate detached clean-checkout worktree is `C:/Users/ASUS/Documents/ChatGPT/ecg-insight-6b-clean-verification`; it contains no checked-out LUDB dataset. No worktree or branch was removed. None of the integration commits was pushed, merged into `master`, or deployed.

The recovered Phase 6B/6B-R modules, tests and reports were selectively staged; the input dataset ZIP, raw signals, annotations, private allocation manifest, credentials, production files and user viewer edit were excluded. Prior Git objects and historical classifications were retained as they stood. The qualification of the actual checkout and any scientific limitations are separate from this Git history; see [verification](#clean-checkout-verification) and [closure](#engineering-closure).


## Clean-checkout verification

### Checkout and scope

A fresh detached worktree at `C:/Users/ASUS/Documents/ChatGPT/ecg-insight-6b-clean-verification` was created from integrated commit `a8f7d50000faa28c810d2b9354eac216bd5e057a`, with the normal Windows `core.autocrlf=true` setting. The separate integration branch worktree is `C:/Users/ASUS/Documents/ChatGPT/ecg-insight-6b-finalization`; the starting workspace and its user-modified viewer were not copied into either checkout. This result is evidence for that integrated source tree; the final documentation-only closure commit and its checkout require their own identity check, since a document cannot embed its own final commit hash without changing it.

The clean checkout contains the Phase 6B and Phase 6B-R source files, package initializers, tests and reports. It does not contain LUDB waveform data or a private test manifest, nor is it expected to. Verification reused the existing external backend virtual environment via its absolute Python executable, with working directory set to the clean checkout's `backend`, `PYTHONPATH` cleared and `AI_PROVIDER=none`. This demonstrates source availability and import resolution using an existing environment; it is not an independently built clean virtual environment. No paid or external AI requests were made.

### Imports, tests and dependencies

All five required imports succeeded, and each module's resolved `__file__` was checked to be inside the clean checkout rather than the original worktree:

- `research.priority6b.acquisition`
- `research.priority6b.ludb_reference`
- `research.priority6b.qualify_development`
- `research.priority6br.association`
- `research.priority6br.review_development`

With Python 3.13.14 from the pre-existing virtual environment, the following was run from the clean checkout's `backend`; `<existing-venv-python>` denotes the explicit absolute path to that environment's interpreter:

```powershell
$env:AI_PROVIDER = 'none'
$env:PYTHONPATH = ''
$env:PYTHONDONTWRITEBYTECODE = '1'
& '<existing-venv-python>' -m pytest -q -p no:cacheprovider tests/test_priority6b_acquisition.py tests/test_priority6b_reference.py tests/test_priority6br_association.py tests/test_measurement_validity.py tests/test_delineation.py
```

**Result: 84 passed, four warnings in 46.03 seconds.** Two warnings are dependency deprecations and two are NumPy warnings from deliberately nonfinite signal inputs. These include synthetic parser, matching and reference cases and existing validity/delineation compatibility tests. They are not independent accuracy evidence. Ruff passed on both integrated research directories and the three Phase 6B/6B-R test files. `uv lock --check --offline` succeeded, resolving 74 packages using CPython 3.14.4; this is a lock-consistency check, not an installation, and is separate from the Python 3.13.14 test interpreter. No dependency change was required.

### Development-only data smoke

The previously acquired external staged LUDB development partition was supplied by an explicit runtime path; no dataset was copied into the checkout, re-downloaded, re-extracted or repartitioned. Running the Phase 6B-R structural reviewer on the first 16 development-manifest records and 12 leads per record produced aggregate SHA-256 `4683902847d067ab6e3076f0aab1b01c2eef531fa9e1569b430522a7dfed345b`, exactly matching the historical Phase 6B-R result under the documented input and source conditions. The existing development allowlist was used; the cooperative developer event log was appended as designed. No reserved signal or annotation was accessed, and no independent PQRST accuracy scoring was performed. The log is not a tamper-proof access audit. This smoke establishes a bounded, repeatable development-data path in the current environment; it does not establish annotation accuracy, subject independence, sealed custody or clinical validity.

### Byte identity and line endings

The integration adds narrowly scoped `.gitattributes` rules in `backend/research/`, `backend/tests/` and `docs/priority6/` to materialize the relevant Phase 6 Python sources, tests and reports as LF on Windows, without changing historical source or report Git blobs. In the detached checkout, all 15 recovered Phase 6B files and all 12 Phase 6B-R files were byte-identical to their original working counterparts. Four of six Phase 6A documents were also byte-identical. Each of the other two original Phase 6A working files contains one historical CRLF line ending where its original Git blob already contains LF; the LF checkout therefore differs in working-byte SHA-256 while preserving the historical committed Git content. The new attribute policy cannot reproduce those two original mixed-byte working-file hashes without changing the preserved committed evidence; neither report was rewritten to do so.

A historical unrelated clean-checkout source-guard limitation involving an ignored input manifest and CRLF-versus-LF expectations remains documented in the earlier Priority 5 and Phase 6A evidence. That guard was not rerun here, and the new scoped LF rules do not by themselves establish that the unrelated historical guard passes. No guard was weakened.

The original full LUDB source and historical evidence remain external; no actual clinical or scientific promotion follows from a passing checkout test. LUDB remains development or descriptive only for the selected pipeline, and independent evaluation remains blocked pending reference qualification, an eligible independent resource, subject linkage, enforceable custody and prospective scientific acceptance requirements.
