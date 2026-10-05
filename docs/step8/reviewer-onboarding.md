# Reviewer recruitment and onboarding

## Current position

The project lead confirmed that reviewers are **not arranged**. Recruitment and onboarding materials are prepared; no reviewer identities, qualifications, agreements or annotations have been fabricated. No invitation has been sent and no reviewer has been assigned.

The next external task is to identify **two qualified independent ECG reviewers and a distinct qualified adjudicator**. The tools below support assignment once real evidence is supplied. They cannot supply professional expertise or verify credentials without a human custodian.

See [current onboarding status](reviewer-onboarding-status.json) and [executed verification](reviewer-onboarding-verification.json). Both actual registries are blank and assignment is blocked; successful assignment/release test cases use synthetic reviewers only in temporary test directories.

## Materials ready to use

### New-patient pilot: 400 windows

- [Recruitment message draft](../../backend/research/step8-output/reviewer-onboarding-pilot-v1/recruitment-draft.txt).
- [Reviewer instructions](../../backend/research/step8-output/reviewer-onboarding-pilot-v1/reviewer-instructions.md).
- Intake forms: [R1](../../backend/research/step8-output/reviewer-onboarding-pilot-v1/R1-intake.md), [R2](../../backend/research/step8-output/reviewer-onboarding-pilot-v1/R2-intake.md), [adjudicator](../../backend/research/step8-output/reviewer-onboarding-pilot-v1/adjudicator-intake.md).
- [Private candidate registry template](../../backend/research/step8-output/reviewer-onboarding-pilot-v1/custodian/candidate-registry.template.json).
- [Assignment readiness](../../backend/research/step8-output/reviewer-onboarding-pilot-v1/custodian/readiness.json).

Allow approximately **3.3–6.7 hours per independent reviewer**, before onboarding, breaks and difficult cases. Adjudication time depends on the disagreements. Availability, timing, compensation and recognition must be agreed with the people involved; the draft makes no commitment.

### Historical diagnostic packet: eight windows

The [separate diagnostic onboarding kit](../../backend/research/step8-output/reviewer-onboarding-diagnostic-v1/README.md) covers the eight historical development cases. Their responses remain separate from the 400-window pilot and count as zero new-patient windows. The same qualified people may review both packets if their consent and blinding attestations cover each packet, but each has its own assignment record.

## Qualification and assignment

The following are operational requirements for this research project, not universal professional certification rules:

1. Record each person's stable project ID, ECG-reading qualification/training, and relevant practical experience. The custodian must assess whether that experience covers QRS identification in noisy ECG and unusual rhythms. Software does not judge the truth or adequacy of a credential string.
2. Record a checkable qualification evidence reference, the verifying person's ID, and the date. Self-verification alone is not accepted. Avoid collecting identity-document numbers or unnecessary personal information.
3. Obtain the person's agreement to participate and work independently under the supplied instructions. Record when they read and accepted the protocol. Do not preselect agreement on their behalf.
4. Ask whether they have seen this packet's answer keys or model predictions. A positive or missing attestation blocks assignment under this protocol. Do not remove a disclosure to bypass the check; document the exposure and select an appropriate unexposed reviewer or record a protocol amendment.
5. Verify that R1, R2 and the adjudicator are three distinct people. The assigned registry is bound to the exact packet, source manifest and reviewer-protocol hash.
6. Only then generate local release files. Give R1 and R2 only their respective ZIP, their own assignment note and the shared reviewer instructions. Keep custodian files and the other reviewer's responses private.

The project lead selects and contacts candidates. The custodian handles qualification records, assignment and private response collection; these roles may be held by the project lead. No automated outreach or credential-authentication service is used.

## Commands

Run from `backend` with `.venv/Scripts/python.exe`. Generated outputs are exclusive; use a new filename for each revision. Real candidate and assignment records should stay in the Git-ignored `research/step8-output/` directory.

Prepare a kit for any existing packet:

```powershell
.venv/Scripts/python.exe -m research.step8 prepare-reviewers --manifest research/step8-output/annotation-pilot-v1/packet/custodian/manifest.json --output research/step8-output/reviewer-onboarding-pilot-v1
```

This kit already exists. Copy its candidate template to a new file named `candidates-v1.json` in that kit's custodian folder. Transcribe the genuine intake responses and custodian checks. Dates use `YYYY-MM-DD`; verification references must point to actual checked evidence. Then:

```powershell
$packetManifest = 'research/step8-output/annotation-pilot-v1/packet/custodian/manifest.json'
$candidatesFile = 'research/step8-output/reviewer-onboarding-pilot-v1/custodian/candidates-v1.json'
$assignmentFile = 'research/step8-output/reviewer-onboarding-pilot-v1/custodian/assigned-reviewers-v1.json'
.venv/Scripts/python.exe -m research.step8 reviewer-status --manifest $packetManifest --registry $candidatesFile --output research/step8-output/reviewer-status-v1.json
.venv/Scripts/python.exe -m research.step8 assign-reviewers --manifest $packetManifest --registry $candidatesFile --output $assignmentFile
.venv/Scripts/python.exe -m research.step8 release-reviewers --manifest $packetManifest --registry $assignmentFile --input research/step8-output/annotation-pilot-v1/packet --output research/step8-output/reviewer-release-v1
```

`reviewer-status` lists missing requirements. `assign-reviewers` refuses an incomplete record. `release-reviewers` rechecks assignment and ZIP blinding and creates local files; **it sends no messages**. Hashes detect changes relative to the recorded assignment; they do not authenticate a human or replace qualification checks.

## Annotation collection and adjudication

R1 and R2 review independently and return their JSON exports privately. Preserve the original submissions and the candidate/assigned registries. Both exports must match their assigned identities and packet and must include every case exactly once. Blank responses fail import; `uncertain` is a valid human answer.

```powershell
.venv/Scripts/python.exe -m research.step8 import --manifest $packetManifest --registry $assignmentFile --r1 R1-responses.json --r2 R2-responses.json --output research/step8-output/pilot-reviews-v1.json
```

The import result includes the assignment record, protocol and assignment hashes, original reviewer responses and any disagreements. Give disagreements to the third reviewer only after the two independent submissions have been preserved. Import the completed adjudication using `--adjudications adjudication.json` and a new output path; preserve rationale and remaining uncertainty.

The older three-field registry templates in the original packets are retained as historical preparation artifacts. Current imports require the documented version-2 assignment created by `assign-reviewers`; a bare `verified: true` flag is insufficient. No existing human annotations required migration because none had been collected.

## Scientific work still pending

No training, calibration or independent evaluation has been performed on the new cohort. Its intended source-URD enrichment was unavailable. Expert labels must establish readable/unreadable support and may show that additional difficult cases are needed. Reviewer recruitment does not close the severe-noise diversity or model-generalization obstacles.
