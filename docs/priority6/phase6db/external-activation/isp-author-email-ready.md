# ISP v2 author inquiry — copy-ready draft

**Status: `NOT_SENT`**
**Recommended initial recipient:** Aram Avetisyan — `a.a.avetisyan@ispras.ru`
**Contact source:** first-listed author email in the [arXiv paper](https://arxiv.org/html/2406.02711). The paper does not designate a corresponding author. This recommendation does not establish that Mr. Avetisyan is the rights holder or authorized respondent for every topic. Do not add other authors unless the user chooses to do so or the recipient refers the inquiry.

**Subject:** Clarification request: ISP ECG delineation v2 provenance, annotations, and research-use scope

Dear Aram Avetisyan,

I’m writing on behalf of ECG Insight, a biomedical engineering research project studying the engineering reliability of ECG waveform delineation. We are assessing whether the ISP ECG delineation dataset v2 (Zenodo DOI `10.5281/zenodo.14679837`) could be suitable for a future, controlled research evaluation.

We have not acquired or inspected the ISP waveform archive, and no independent accuracy scoring has been performed. We are seeking documentation before any acquisition decision. We do not request patient names, identifiers, or other identifiable clinical information. If you are not the appropriate person to answer a question, would you please refer it to the relevant dataset creator or rights holder?

Could you clarify the following, or point us to versioned documentation?

1. **Record counts and version history.** How do the v2 count of 475, the v1 count of 499, and the paper’s narrative count of 530/Table 1 count of 499 reconcile? Are these all record counts? Is there a non-identifying v1-to-v2 inclusion/exclusion crosswalk?
2. **Signal and annotation grids.** What are the native acquisition rate and the sampling rate/grid stored in each v2 signal file? On what grid and origin are annotation coordinates stored? If records or labels were cropped or resampled, what documented transform maps annotation indices to stored source samples? The paper’s 1,000 Hz experiment resampling statement does not answer these source-grid questions.
3. **Subjects, repeats, and published splits.** How many distinct participants and repeat recordings are represented? Is there a custodian-held record-to-subject grouping key? Can the paper’s ISP training/test split be identified by versioned record or subject groups without revealing identities? Are known repeat-recording or cross-dataset overlaps documented?
4. **P/QRS/T labels and leads.** Are boundaries annotated independently for each lead? What are the exact onset/offset semantics, coordinate inclusivity, and lead/record identity rules? Does the release contain explicit wave peaks, or only the six onset/offset classes described in the paper? Are generic QRS-complex markers distinct from anatomical Q/R/S labels?
5. **Annotation workflow.** Did both cardiologists independently annotate every record, or were records divided or reviewed in another way? Were automated suggestions used? How were disagreements handled, and are reviewer-level decisions or separate absent, missing, ambiguous, and not-assessable labels retained?
6. **Same-beat association.** Do the source annotations explicitly link each P and T group to a QRS beat? How should ectopy, multiple plausible waves, incomplete first/last cycles, and ambiguous associations be represented? We will not infer same-beat links from nearest-neighbor timing.
7. **Rights and proposed use.** Zenodo v2 metadata lists CC BY-ND 4.0. Are you or the creators authorized to clarify rights for the archive and annotations? Would controlled internal research, privately stored coordinate-preserving working copies and expert review, and publication of approved aggregate timing results be within the rights you control? We would obtain separate legal/data-rights review and would not redistribute waveforms or individual labels without authorization.
8. **Prior exposure.** The paper reports ISP training and test use. Can you identify the versioned records/subject groups used and whether later public models or labels reuse them? To your knowledge, has ISP or a derivative been used to develop or tune the NeuroKit2 DWT/CWT delineation path or another component of the selected ECG Insight pipeline? A bounded provenance statement is sufficient; no identities are requested.

ECG Insight’s possible future use would compare a frozen delineation pipeline and research-only candidates with independently qualified references under controlled custody. It is not a clinical deployment, diagnostic service, or request to train a model on ISP. Any future work would require separate rights, clinical, statistical, and custody approvals before data access.

Thank you for your time. If another creator or rights contact is better placed to respond, a referral would be very helpful.

Regards,
ECG Insight research team

## User authorization boundary

This is a draft for review only. Do not send until the user confirms the recipient and authorizes the communication. The existing [`author-response-register.json`](../author-response-register.json) remains `NOT_SENT`; identifying a public email does not change that status.
