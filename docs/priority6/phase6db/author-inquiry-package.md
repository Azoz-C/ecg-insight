# ISP v2 author inquiry package

**Status: `NOT_SENT`.** No author, Zenodo contact, or institution was contacted during Phase 6D-B. No dataset archive was downloaded.

## Contact route and provenance

The v2 Zenodo record lists five creators but no designated contact person in its public page. The arXiv paper's author footnote publishes these email addresses in author order: Aram Avetisyan — `a.a.avetisyan@ispras.ru`; Nikolas Khachaturov — `nickhach23@gmail.com`; Ariana Asatryan — `arianasatryan@gmail.com`; Shahane Tigranyan — `shahane.tigranyan99@gmail.com`; Yury Markin — `ustas@ispras.ru`. The article does not identify a corresponding author. The user should select whom to address; the repository does not send messages. Sources: [Zenodo v2 creator list](https://zenodo.org/records/14679837) and [arXiv paper author/contact footnote](https://arxiv.org/html/2406.02711).

Zenodo's own FAQ says research-specific questions should be directed to record authors, for example through their affiliation or record contact information; Zenodo support is not the scientific content authority ([Zenodo FAQ](https://support.zenodo.org/help/en-gb/2-content/211-can-i-get-more-information-about-zenodo-records)). The paper footnote is the only verified public author email route found in this bounded review.

## Settled public facts and remaining questions

The latest record is v2, DOI `10.5281/zenodo.14679837`, published 2025-01-17, with a 41,016,366-byte ZIP whose published checksum is MD5 `a070d5f7d5ff88ce823dbedc7412ee28`; Zenodo's current API reports `cc-by-nd-4.0` and open access. The v2 page says 475 records. The v1 page says 499, while the paper says 530 in its narrative and 499 in Table 1. The paper explicitly says its experiments resampled records to 1,000 Hz and describes six onset/offset classes; this is not evidence of the archive's native/stored grid or explicit peak labels. The exact creator annotation split, source grid, subject linkage, explicit same-beat P/T mapping, rights-holder authority, and paper split membership remain unresolved. See the [Phase 6D-A provenance audit](../phase6da/isp-v2-provenance-audit.md).

## Intended use description for review

ECG Insight is preparing a future, controlled research comparison of its frozen existing delineation method and research-only candidates against qualified ECG waveform references. The intended study would preserve record/subject grouping, use blinded expert reference review, report coverage and timing errors with subject-cluster uncertainty, and release only rights-approved aggregate results. It is not a diagnostic deployment, clinical-care tool, regulatory submission, model-training plan, or request to redistribute waveforms or individual labels. No archive has been obtained and no evaluation is authorized. The eventual use and exact endpoints require clinical, statistical, custodian, and rights review before data access.

## Unsent email draft

**To:** Select from the publicly listed creator addresses above; no corresponding author is designated.
**Subject:** Clarification request: ISP ECG delineation v2 provenance and evaluation use

Dear ISP dataset creators,

We are preparing a controlled research qualification of ECG waveform-boundary references for the ISP ECG delineation dataset v2 (Zenodo DOI `10.5281/zenodo.14679837`). We have not downloaded or inspected the waveform archive and have not evaluated any records. Could you provide or point us to versioned documentation addressing the following?

1. How do the v2 count of 475, the v1 count of 499, and the paper's narrative count of 530/Table 1 count of 499 reconcile? Are these record counts, and is there a non-identifying v1-to-v2 inclusion/exclusion crosswalk?
2. What are the acquisition sampling rate and the sample grid stored in each v2 signal file? On what grid and origin are annotation coordinates stored? If signals or labels were cropped/resampled, what exact transform maps labels to stored source samples? The paper's 1,000-Hz experimental resampling statement does not resolve these source details.
3. How many distinct participants and repeat recordings are represented? Is there a custodian-held record-to-subject key and a subject-grouped split manifest for the paper's ISP training/test work? Are known duplicate/repeat relationships or cross-dataset overlaps documented? We do not request identities.
4. Are P/QRS/T boundary annotations lead-specific? What are the exact boundary-label semantics, coordinate inclusivity, and record/lead identity rules? Does the release contain explicit peaks or only the six onset/offset classes described in the paper?
5. Did both cardiologists independently annotate every record, or did they divide/review records? Were any automated suggestions used? What disagreement, consensus, or third-review procedure was used, and are absent, missing, ambiguous, or not-assessable annotations separately represented?
6. Do labels explicitly link each P/T group to a QRS beat? If not, can you clarify the intended beat interpretation for ectopy, multiple candidates, boundary-limited beats, and ambiguous cycles? We will not infer links from nearest-neighbor timing.
7. The v2 Zenodo metadata identifies CC BY-ND 4.0. Are you the rights holder or authorized contact for the waveform and annotation files, and can you clarify whether controlled internal evaluation, privately stored coordinate-preserving working copies and expert adjudication, and publication of aggregate timing metrics are compatible with the rights you control? We will obtain independent legal review and will not redistribute derived labels without authorization.
8. The paper reports ISP training and test use. Can you identify the versioned records or subject groups in those splits and whether later publicly released models or labels reuse them? Has the ISP dataset or a derivative influenced development of the NeuroKit2 DWT/CWT delineation path or another selected ECG Insight dependency? We seek a bounded provenance statement, not identities.

This request is for documentation only. We would keep any future authorized source data under an independent custodian and would not publish waveforms or patient-level labels. No dataset access, acquisition, or evaluation is requested by this draft.

Thank you for your time.

Regards,
ECG Insight research team

## Response capture

Do not paste personal identifiers, patient information, or raw data into Git. A recipient's response should be captured in the protected project record, with date, source identity, exact question IDs addressed, attached-document hashes, reviewer/verifier, and any restrictions. Only a privacy-safe status and non-sensitive evidence citation should later be copied into the repository. The blank machine register is [`author-response-register.json`](author-response-register.json).
