# Priority 5R remediation audit and starting freeze

Starting HEAD: `a33e2def5adc0c5b7613da24c32cbc473f92ce19`, branch `feature/priority5-signal-quality`. Initial status included one modified tracked file, `frontend/components/ecg/ecg-viewer.tsx`. Its pre-existing, uncommitted diff changes the legend to state when quality evidence is loading/unavailable; it is preserved, and a copy of the starting diff was saved outside the repository for comparison. No staged or other untracked changes appeared in the initial status. No reset, overwrite, or new branch on top of uncommitted work was used.

## Gaps and design

The existing read-only `GET /api/ecg/{id}/quality/evidence` computes 10-second, source-grid observed-only windows and enforces 1,000-window and interval bounds. Baseline and configured mains features are descriptive only, 50 and 60 Hz are not independently shown, transient variability is not localized, and plateaus crossing grid boundaries may be missed. The workspace fetches a whole recording and treats requests exceeding the cap as unavailable. Reports need the actual scope of any partial result. Historical trained models and their research-only status are unchanged. The new design retains the API route, structural validity partition, immutable revision identity, explicit sampling constraints and processing isolation; it adds bounded, qualified descriptive evidence and automatic viewport-oriented retrieval. It does not invent clinically calibrated thresholds or causally attribute motion.

## Protected-source SHA-256 freeze

| File | SHA-256 |
|---|---|
| `backend/app/processing/validity.py` | `7422f56fd17d6a3c85bfb51db5a7847c6add23fb08c48139e4949a9199ee98db` |
| `backend/app/processing/qualified.py` | `f6a5daedf2f6139e2c35292617d8e59937f7f5bace9d4b9911dda56d4207a3fc` |
| `backend/app/processing/pipeline.py` | `cc364769fe590b4ecdcc3329ddaac1165579e92bb73ea7d6141626e09ef86b0d` |
| `backend/app/processing/peaks.py` | `85893060fa59dc4f8747c946068dc7d1367c06b8ee6a6137595cbfd76873a987` |
| `backend/app/processing/beats.py` | `7cb1751ec2986521f5728f7e61035636c0c1038cf0b79116a45613f113897821` |
| `backend/app/processing/delineation.py` | `0a118cde853aab69806cab8369766a0d5fb488b055bad1928992d24607381a5f` |
| `backend/app/ai/context.py` | `109ca21ab5382419613f501936f788c1ba2e431b63c777363068883d60b7b506` |

The Priority 5 audit, implementation, scientific evaluation and handoff under `docs/priority5/` are frozen historical evidence; no historical result will be changed. C03 is not promoted; production QRS/morphology usability stays undetermined. No assistant or external API work is planned.
