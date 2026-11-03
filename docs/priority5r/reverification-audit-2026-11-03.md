# Priority 5R re-verification audit — 2026-11-03

## Starting repository state

At the start of this audit the branch was `feature/priority5-signal-quality`, HEAD `f65479a284c3c08bc31cee2246b10d8b1317f35a`. `git status --porcelain=v1 --untracked-files=all` reported one unstaged modification: `frontend/components/ecg/ecg-viewer.tsx`. The change preserves the conditional legend that explains when quality evidence is loading or unavailable; it was already documented as user-owned and intentionally unstaged in the prior [closure report](closure-report.md). Its working-file SHA-256 at audit start was `c3c97a0ec71e0a2a9ca93d0e8107ffd01eb953cebb7090385e4e7a34ed0be8b9`. There were no staged or untracked files at that observation. This observation predates any work performed in the present turn.

The HEAD already contains `cb1e9fc25ca3a6e8967df41182d7e832e918af34` (localized evidence), `66f0c57b460289ef9ba52638fcfc387140e08768` (bounded viewport retrieval), and `f65479a284c3c08bc31cee2246b10d8b1317f35a` (the prior P5R closure documentation). The task's stated P5 commits `f2350a8` and `291d244` are earlier history, not the current HEAD. No change to the existing `docs/priority5/` files was found between the P5 handoff commit `a33e2def5adc0c5b7613da24c32cbc473f92ce19` and the audit HEAD.

## Existing implementation and limitations

The existing P5R engine reports descriptive baseline and 50/60 Hz spectral ratios with Nyquist and duration restrictions, localized peer-relative variability without an artifact threshold, and flatline/candidate clipping with bounded same-span context. It retains observed-sample provenance and does not infer motion or clinical usability. The prior closure reports and their historical test results are in [artifact evidence](artifact-evidence-report.md), [long recording](long-recording-report.md), and [verification](verification-report.md).

The existing frontend hook requests an active viewport, with 300-second and 500,000-sample bounds, a bounded eight-entry in-memory cache, response identity validation and cancellation. A viewport larger than a single bounded request receives its first portion and explicitly marks the remainder unloaded; navigating or zooming initiates another request. The report identifies its assessed scope. This is a documented limitation, not an assertion that a whole wide viewport has been assessed. The quality endpoint reads a bounded raw archive region but a compressed seek may still require linear decompression and a partial read does not verify the full-member CRC.

Stage A/B remain research-only. QRS and morphology usability remain unable to determine; C03 is not promoted; P3 real-provider verification remains deferred. The earlier closure decision is engineering-only and does not confer clinical validation.

## Protected-source identities

These current SHA-256 values match the seven starting hashes in the prior [remediation audit](remediation-audit.md). No committed or local diff was found for these paths from `a33e2def5adc0c5b7613da24c32cbc473f92ce19` through audit HEAD.

| Path | SHA-256 |
|---|---|
| `backend/app/processing/validity.py` | `7422f56fd17d6a3c85bfb51db5a7847c6add23fb08c48139e4949a9199ee98db` |
| `backend/app/processing/qualified.py` | `f6a5daedf2f6139e2c35292617d8e59937f7f5bace9d4b9911dda56d4207a3fc` |
| `backend/app/processing/pipeline.py` | `cc364769fe590b4ecdcc3329ddaac1165579e92bb73ea7d6141626e09ef86b0d` |
| `backend/app/processing/peaks.py` | `85893060fa59dc4f8747c946068dc7d1367c06b8ee6a6137595cbfd76873a987` |
| `backend/app/processing/beats.py` | `7cb1751ec2986521f5728f7e61035636c0c1038cf0b79116a45613f113897821` |
| `backend/app/processing/delineation.py` | `0a118cde853aab69806cab8369766a0d5fb488b055bad1928992d24607381a5f` |
| `backend/app/ai/context.py` | `109ca21ab5382419613f501936f788c1ba2e431b63c777363068883d60b7b506` |

Additional current identities, with no committed or local diff from the P5 handoff: `backend/app/ai/providers.py` = `e4e1b53a6023afdebb05298c9f194143b030acba965f641901c6a258d1ab9a12`; `backend/app/config.py` = `1aaf0fd1e864f798d1279aaaa41ea613782717920d9df628e102600a8b9dd4da`; `backend/research/priority2r/candidates.py` = `d187e51ecb642930268f96f65bcb3e33728c25347994b855321e781c80673983`.

This audit records source identity and previously documented findings only. It makes no claim that historical test results were rerun during this audit.

## Re-verification corrections

The current UI had two confirmed presentation defects: missing or nonfinite request metadata could leave the quality panel in a perpetual loading state, and a completed bounded viewport could still be described as “being loaded.” The hook now reports unavailable metadata explicitly; the workspace says its bounded portion was requested while the remainder is unloaded. The pre-existing viewer legend was not modified in this work.

The Priority 2R integrity test strictly enumerates authorized later source hashes. The intentional one-line workspace wording change is pinned as `af1ff2ef358352d1e95aced5e40bb2c0011965b2812a46a58d8b665abd394004`; other workspace bytes still fail the guard. Re-running that test also exposed a pre-existing mismatch for `frontend/tests/importing.spec.ts`: commit `66f0c57` had added channel/revision assertions and a scoped timeout, but its exact `8cb8814df6008da12a26188a294ac5494d977dc282c71527716b083d7e7b9e52` hash had not been authorized by the guard. That committed test revision is now explicitly pinned alongside the original. Neither change exempts a path from integrity checking or changes the scientific sources.
