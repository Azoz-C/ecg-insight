# ISP ECG delineation dataset v2: provenance and eligibility audit

**Evidence review date:** 2026-11-05. **Decision:** `PROVISIONAL_CANDIDATE_FOR_INDEPENDENT_EVALUATION`. This means ISP v2 merits a controlled qualification step. It is not a qualified independent test, and no acquisition or scoring is authorized by this report.

## Release identity

| Property | Verified evidence | Qualification |
|---|---|---|
| Dataset name | ISP ECG delineation dataset | Official Zenodo record. |
| Current record | [Zenodo v2](https://zenodo.org/records/14679837), DOI `10.5281/zenodo.14679837` | Release dated 2025-01-17; the official record labels it v2. |
| Version lineage | [Zenodo versions API](https://zenodo.org/api/records/14679837/versions) identifies v2 as the latest version under concept record `11472365`; [v1](https://zenodo.org/records/11472366) is the earlier version, DOI `10.5281/zenodo.11472366`. | The paper's DOI `10.5281/zenodo.11472365` is the concept DOI, not a third archive. This resolves the DOI difference but not the record-count difference. |
| Creators | Aram Avetisyan, Nikolas Khachaturov, Ariana Asatryan, Shahane Tigranyan, Yury Markin | Same creator list in version records. |
| v2 archive | `isp_delineation_dataset.zip`, 41,016,366 bytes; Zenodo publishes MD5 `a070d5f7d5ff88ce823dbedc7412ee28`. | Metadata advertises MD5, not SHA-256. The archive was not downloaded or inspected in Phase 6D-A. |
| v1 archive | `isp_segmentation_dataset.zip`, 43,091,833 bytes; MD5 `1ccd51e502d1af69b26e7e2b8af0cce7`. | The v1 record indicates a newer version exists. No archive comparison was performed. |
| Release rights | The v2 and v1 Zenodo REST metadata identify `CC BY-ND 4.0`; v2 access is listed as open. | This is a metadata finding, not legal advice or proof that every archive component is controlled by the same rights holder. See the rights section below. |

Source retrieval was limited to official Zenodo record pages and public REST metadata; no waveform archive was downloaded. The v2 HTML page reports publication on January 17, 2025, 475 records, the archive name and MD5. The v1 page reports June 4, 2024, 499 records and its distinct archive. See [v2 record](https://zenodo.org/records/14679837), [v1 record](https://zenodo.org/records/11472366), and the [Zenodo version API](https://zenodo.org/api/records/14679837/versions).

## Record-count discrepancy

Three figures appear in authoritative materials:

1. The v2 Zenodo description reports **475 records**.
2. The v1 Zenodo description reports **499 records**.
3. The 2024 arXiv paper calls ISP a collection of **530** labeled 10-second 12-lead records in its narrative, while its Table 1 reports **499** records. The paper cites the concept DOI corresponding to the v1/v2 Zenodo version family.

The release metadata and the paper do not state whether these counts refer to acquired recordings, records after quality/exclusion filters, labeled records, unique subjects, or an experimental split. They do not provide a v2 change log or record-level crosswalk. Accordingly, **the discrepancy is unresolved**. The 475/499/530 figures must not be treated as subject counts, and no subset may be chosen by guessing which records were removed. Ask the dataset creators for a version-specific inclusion/exclusion and record-identity reconciliation before acquisition or partitioning.

Sources: [arXiv paper, §2.1 and Table 1](https://arxiv.org/html/2406.02711#S2), [v1 record](https://zenodo.org/records/11472366), [v2 record](https://zenodo.org/records/14679837).

## Signal and coordinate characteristics

The paper describes the collected ISP signals as 10-second, 12-lead records. It also says **all records were resampled to 1,000 Hz for the model experiments**. That experimental rate does not establish native acquisition rate, stored archive rate, units, calibration, integer encoding, lead ordering, baseline representation, annotation coordinate grid, or an index mapping between the original and resampled records. It does not prove that v2 contains exactly the signals described by every statement in the 2024 paper.

| Characteristic | Finding | Evaluation consequence |
|---|---|---|
| Native acquisition sample rate | Not found in v2 metadata or the inspected paper. | Unresolved; do not convert annotation indices to seconds or another grid. |
| Stored archive sample rate and format | Archive is a ZIP by name; contents not inspected. No file-level schema in the public record metadata. | Unresolved until authorized acquisition and header-level audit. |
| Experimental rate | Paper says records were resampled to 1,000 Hz for its model experiments. | Not a source-grid specification; do not use as a mapping assumption. |
| Duration and lead count | Paper describes 10-second, 12-lead recordings. | Public paper description only; verify against v2 file headers before use. |
| Lead names/order, units, calibration, digital format, invalid samples | Not established by public release metadata inspected here. | Must be verified from authoritative documentation and file headers before parser qualification. |
| Annotation coordinate grid and origin | Not documented in the inspected materials. | Endpoint comparison is blocked until source indices and any resampling transform are documented. |
| Missing/invalid signal conventions | Not established. | Must be measured from headers/records under authorized access; no implicit interpolation. |

The paper's 1,000-Hz statement appears in [§2.3 Implementation Details](https://arxiv.org/html/2406.02711#S2.SS3). The original waveform grid remains unknown.

## Annotation provenance matrix

| Requirement | Public evidence | Status | Unresolved issue and consequence |
|---|---|---|---|
| Who annotated | Zenodo describes the dataset as delineated by two cardiologists; the paper repeats that statement. | Partial | Qualifications, institutions, reader roles and independence are not specified. |
| Did both reviewers independently annotate every record? | No per-reader scope or coverage statement found. | Unresolved | Cannot infer two independent labels per wave or estimate inter-reader agreement. |
| Manual versus machine-assisted labeling | Zenodo says “manually segmented”; detailed tool/assistance workflow not found. | Partial | Ask what was manually marked, which algorithms/tools were used, and whether any automated initial labels were corrected. |
| Disagreement and consensus | No disagreement retention, consensus rule, third-reader process or adjudication log found. | Unresolved | Two cardiologist names/roles do not establish adjudication of each endpoint. |
| Wave labels | The paper describes P, QRS and T segment labels with onset/offset fiducials. | Partial | The v2 record does not publish a machine-readable label specification. Confirm boundary definitions, inclusivity and separate absent/missing/ambiguous labels. |
| Peaks | The paper's stated six outputs are P/QRS/T onsets and offsets. | Unresolved/likely absent | Do not infer P or T peaks, nor reinterpret a QRS segment or generic marker as anatomical R/Q/S. |
| Lead specificity | Paper describes 12-lead records and segment masks; it does not unambiguously state whether every annotation is independent per lead or copied/global. | Unresolved | Same-lead scoring is blocked until lead mapping is explicit. |
| Same-beat association | No explicit P/T-to-QRS association semantics or adjudication is documented in the inspected materials. | Unresolved | PR, QT and P-duration references cannot be formed from annotation order or nearest-neighbor pairing. |
| Uncertainty and missingness | No annotation-level confidence, uncertainty, absent-wave, uninterpretable-wave or missing-label schema was found. | Unresolved | Ambiguous cases must be qualified or excluded as `NOT_EVALUABLE`, not treated as absence. |
| Coordinate provenance | Experiment resampling is stated, but native rate and annotation grid are not. | Unresolved | No index conversion may be guessed. |

The public statements “delineated by two cardiologists” and “manually segmented” are useful provenance claims, not proof of independent dual review, consensus, or adjudication for every record. The arXiv paper reports six endpoint classes (wave onsets and offsets), not peak labels, in [§2.3](https://arxiv.org/html/2406.02711#S2.SS3).

## Subject structure and overlap

No verified distinct-subject count, record-to-subject key, repeat-recording map, acquisition site/time metadata, or patient-level split manifest was found in the v2 record metadata or the inspected paper. Record count is not subject count. Public sources do not establish whether records overlap with LUDB, QTDB, or other public cohorts. No waveform-based duplicate search or re-identification was attempted.

An independent custodian must establish subject grouping from authorized source metadata, check duplicate/repeat recordings and known cross-dataset overlap without re-identification, then keep every record/lead from a subject together. If subject linkage cannot be established, subject-cluster inference and an independent subject-disjoint partition remain blocked.

## Prior use and contamination

**Confirmed public prior use:** The dataset creators trained ECG-CODE on an ISP training dataset and evaluated on an ISP test dataset; they also report using PTB-XL for pseudolabeling and fine-tuning. The inspected paper does not document a patient grouping key, exact allocation rule, or record-level ISP split manifest. Consequently, it is unknown which ISP records/subjects were in that paper's training, tuning or test portions. Source: [arXiv §2.1, §2.3 and §3.1](https://arxiv.org/html/2406.02711).

**Current ECG Insight pipeline audit:** The current project selects `dwt_cwt_onset`; its DWT/P/T path uses pinned NeuroKit2 0.3.0, with the project CWT QRS-onset refinement and the protected project R-peak pathway. Phase 6B-R documents confirmed NeuroKit2 LUDB parameter-development exposure, not ISP exposure. A bounded repository/source-history search in the current checkout found no `ISP` identifier, DOI or ISP dataset reference in `backend/app`, `backend/research`, or `backend/tests`, and no Git-history hit for `ISP` in those paths. The public NeuroKit source examined documents DWT delineation but this search did not establish universal non-exposure by all upstream contributors or method authors.

Classification by exposure type:

| Exposure category | Classification | Scope |
|---|---|---|
| ISP use by the dataset creators' ECG-CODE work | `CONFIRMED_PRIOR_USE` | Their model training and ISP test evaluation are documented. This is not evidence that ECG Insight's selected DWT/CWT pipeline was tuned on ISP. |
| ISP use by ECG Insight source and history | `NO_PRIOR_USE_FOUND_IN_DEFINED_AUDIT` | Bounded search of application, research, tests and Git history; not a universal non-exposure guarantee. |
| ISP use in all relevant upstream DWT/CWT/R-detector development | `UNKNOWN` | The bounded audit is not an exhaustive transitive literature or developer-attestation audit. |
| Contamination of specific ISP records by the creators' development | `UNKNOWN` | The ISP subject/record split manifest was not found. |

The paper's use of ISP by another model is a known public exposure. It does not automatically disqualify ISP for external evaluation of ECG Insight's algorithm, but public availability, unknown prior pipeline exposure, unknown overlap, and unidentified split membership prevent an untouched-cohort claim. The Phase 6B-R LUDB exposure finding remains unchanged: LUDB is `DEVELOPMENT_OR_DESCRIPTIVE_ONLY` for the selected NeuroKit2 pipeline.

## Rights assessment

Zenodo's versioned REST metadata lists **CC BY-ND 4.0** for ISP v2 (and v1). The license permits use under attribution and no-derivatives terms, but whether a proposed technical operation, transformed annotation product, waveform display, redistributed label export, or publication supplement constitutes adaptation or implicates other rights requires a rights holder or qualified legal review. The paper has its own publication license; it must not be substituted for the dataset license. Metadata does not establish participant consent terms, ethics governance, or all rights held by the uploader.

The Phase 6D-A proposed use is internal controlled research and publication of aggregate results only; raw waveforms and patient-level labels would not be committed or redistributed. This proposed use is **not yet authorized**. Ask the creators/rights holder to confirm research use, attribution, derivative annotation/adjudication handling, and publication of aggregate metrics. Refer to [Zenodo v2 metadata](https://zenodo.org/api/records/14679837), [CC BY-ND 4.0 legal code](https://creativecommons.org/licenses/by-nd/4.0/legalcode), and [CC's statement about other rights](https://creativecommons.org/licenses/by-nd/4.0/legalcode#s2).

## Eligibility decision

**ISP v2: `PROVISIONAL_CANDIDATE_FOR_INDEPENDENT_EVALUATION`.** The versioned release is identifiable, the dataset is described as multi-lead ECG with P/QRS/T boundary annotations and cardiologist involvement, and no ISP use was found in the defined ECG Insight source audit. However, dataset eligibility remains provisional because record counts, native/source grids, subject grouping, annotation workflow and uncertainty, same-beat semantics, rights scope, cross-dataset overlap, and the ISP paper's record split are unresolved. No ISP archive was downloaded and no scoring was performed.

This classification allows only a separately authorized qualification process. Before any sealed evaluation, resolve the creator questions in [the inquiry draft](dataset-author-inquiry-draft.md), obtain expert reference qualification, obtain rights review, establish independent custody, freeze a subject-disjoint allocation, and prospectively approve statistical/clinical criteria.

## Sources consulted (retrieved 2026-11-05)

- [Zenodo v2 record](https://zenodo.org/records/14679837) and [v2 REST metadata](https://zenodo.org/api/records/14679837).
- [Zenodo v1 record](https://zenodo.org/records/11472366) and [v2 version history](https://zenodo.org/api/records/14679837/versions).
- Avetisyan et al., [Self-Trained Model for ECG Complex Delineation, arXiv:2406.02711 v1](https://arxiv.org/html/2406.02711).
- [CC BY-ND 4.0 legal code](https://creativecommons.org/licenses/by-nd/4.0/legalcode).
- Project's prior [NeuroKit/LUDB exposure report](../phase6br/neurokit-ludb-exposure-report.md).
