# Phase 6B artifact recovery and source inventory

Audit date: 2026-11-04. At the start of this finalization, the original workspace was on `codex/priority6-phase6br`, HEAD `48fa1e82ef681ae2ec738cbb3117c1bec9eb2b9e`, with the pre-existing modified viewer and 15 untracked Phase 6B files. Phase 6B had not been committed; the 15 files were recovered directly from the existing local workspace, not recreated or inferred from historical reports. No recovery from backups or Git objects was necessary. Phase 6A's baseline is `314447a02faac5b0686767bb6400d23f5ce48948`. Phase 6B-R is the existing subsequent commit; retain it and its historical conclusions.

All 15 recovered files below matched the independently captured Phase 6B-R starting inventory stored outside the repository as `ecg-phase6br-before.json`. The six individually published Phase 6B implementation/test hashes in the prior [verification](../phase6b/phase6b-verification-report.md) and [development qualification](../phase6b/development-qualification-report.md) reports also agree. The prior 977-file snapshot, consisting of 962 then-tracked working files and these 15 files, was recomputed at the start of finalization: **977 matched, zero changed and zero missing**. This verifies those specific working-file bytes; it does not cover every ignored external file or imply scientific qualification. SHA-256 values below are original working-file bytes, which can differ from Git checkout representations under line-ending conversion.

## Research source and tests

| Original Phase 6B artifact | SHA-256 |
|---|---|
| `backend/research/priority6b/__init__.py` | `e0fc825725702b11381a3f410438480a2efe2ca7249d88334f0a307f21e715fe` |
| `backend/research/priority6b/acquisition.py` | `388f835d541b9e093b4969f5bac6f35fdb620d47a967431238a1afc38c4259e1` |
| `backend/research/priority6b/ludb_reference.py` | `00a6550cf7d2f22662de4d1aa55fa52d003f0596c85352a7d113f21dc98b128e` |
| `backend/research/priority6b/qualify_development.py` | `6cbf61e1ec92e270c1f3080aaedabfcbf3298a3be8eb3d6d7596a78b08d9ac37` |
| `backend/tests/test_priority6b_acquisition.py` | `68bc9c6fb18db581a33d3d7bde8e021733759abb89814ba1a6f720b5f13ae5eb` |
| `backend/tests/test_priority6b_reference.py` | `b559f92c83f566d236422d7f00e2150f3cd8b81f07f434ed320687d0cd1df325` |

## Original scientific and engineering reports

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

## Scope, content and dependency review

The intended version-control payload is the 15 listed text files. The two test modules construct synthetic bytes, signals, annotations and temporary manifests; no actual waveform arrays, per-patient annotation exports, private test-partition manifest, archive or dataset file is among these paths. The code processes externally supplied data and the development runner prints aggregate diagnostics. The acquisition tool can stage a dataset if explicitly invoked, but integration testing must not run that action against the existing dataset. The development helper is a cooperating allowlist, not an independent OS access boundary.

A content scan of all 15 files for common private-key, OpenAI, GitHub, AWS and credential-assignment patterns returned **zero matches**; this is a bounded pattern check, not proof that every conceivable secret format was detected. Historical reports name the local external dataset directory for provenance; this is a filesystem path, not an access credential. No archive, reference signal, waveform, annotation export, secret or custodian manifest is part of the intended commit. Current `backend/pyproject.toml` already declares NumPy and pinned WFDB 4.3.1, along with the project's pytest/Ruff dev group; the runner requires the separately supplied authorized development dataset and existing production processing package. It accepts a caller-specified root rather than a hardcoded local username.

At the starting HEAD no Phase 6B source/test paths were tracked and there were no path conflicts with existing tracked files. The integration's exact Git sequence, resulting commit identities, clean-checkout test results and final artifact presence are documented separately in the [Git integration report](git-integration-report.md) and [clean-checkout verification](clean-checkout-verification.md). The original user-owned viewer hash remained `c3c97a0ec71e0a2a9ca93d0e8107ffd01eb953cebb7090385e4e7a34ed0be8b9` at this audit; do not include it in the recovery commit. No unrecoverable Phase 6B artifact was identified.
