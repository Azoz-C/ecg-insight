# Phase 6B finalization — clean-checkout verification

## Checkout and scope

A fresh detached worktree at `C:/Users/ASUS/Documents/ChatGPT/ecg-insight-6b-clean-verification` was created from integrated commit `a8f7d50000faa28c810d2b9354eac216bd5e057a`, with the normal Windows `core.autocrlf=true` setting. The separate integration branch worktree is `C:/Users/ASUS/Documents/ChatGPT/ecg-insight-6b-finalization`; the starting workspace and its user-modified viewer were not copied into either checkout. This result is evidence for that integrated source tree; the final documentation-only closure commit and its checkout require their own identity check, since a document cannot embed its own final commit hash without changing it.

The clean checkout contains the Phase 6B and Phase 6B-R source files, package initializers, tests and reports. It does not contain LUDB waveform data or a private test manifest, nor is it expected to. Verification reused the existing external backend virtual environment via its absolute Python executable, with working directory set to the clean checkout's `backend`, `PYTHONPATH` cleared and `AI_PROVIDER=none`. This demonstrates source availability and import resolution using an existing environment; it is not an independently built clean virtual environment. No paid or external AI requests were made.

## Imports, tests and dependencies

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

## Development-only data smoke

The previously acquired external staged LUDB development partition was supplied by an explicit runtime path; no dataset was copied into the checkout, re-downloaded, re-extracted or repartitioned. Running the Phase 6B-R structural reviewer on the first 16 development-manifest records and 12 leads per record produced aggregate SHA-256 `4683902847d067ab6e3076f0aab1b01c2eef531fa9e1569b430522a7dfed345b`, exactly matching the historical Phase 6B-R result under the documented input and source conditions. The existing development allowlist was used; the cooperative developer event log was appended as designed. No reserved signal or annotation was accessed, and no independent PQRST accuracy scoring was performed. The log is not a tamper-proof access audit. This smoke establishes a bounded, repeatable development-data path in the current environment; it does not establish annotation accuracy, subject independence, sealed custody or clinical validity.

## Byte identity and line endings

The integration adds narrowly scoped `.gitattributes` rules in `backend/research/`, `backend/tests/` and `docs/priority6/` to materialize the relevant Phase 6 Python sources, tests and reports as LF on Windows, without changing historical source or report Git blobs. In the detached checkout, all 15 recovered Phase 6B files and all 12 Phase 6B-R files were byte-identical to their original working counterparts. Four of six Phase 6A documents were also byte-identical. Each of the other two original Phase 6A working files contains one historical CRLF line ending where its original Git blob already contains LF; the LF checkout therefore differs in working-byte SHA-256 while preserving the historical committed Git content. The new attribute policy cannot reproduce those two original mixed-byte working-file hashes without changing the preserved committed evidence; neither report was rewritten to do so.

A historical unrelated clean-checkout source-guard limitation involving an ignored input manifest and CRLF-versus-LF expectations remains documented in the earlier Priority 5 and Phase 6A evidence. That guard was not rerun here, and the new scoped LF rules do not by themselves establish that the unrelated historical guard passes. No guard was weakened.

The original full LUDB source and historical evidence remain external; no actual clinical or scientific promotion follows from a passing checkout test. LUDB remains development or descriptive only for the selected pipeline, and independent evaluation remains blocked pending reference qualification, an eligible independent resource, subject linkage, enforceable custody and prospective scientific acceptance requirements.
