# Step 7A.2b — SEU-AM-ECG external-replication preflight

**NO-GO — SEU-AM-ECG cannot satisfy the independent-subject / target-alignment requirements**

The decisive failure is **missing episode-to-patient/source-recording linkage**. A source population of 200 patients is described, but the released episode IDs do not identify which patients supplied the 2,154 noise episodes. Six independent positive subjects, their episode counts, and same-subject usable controls therefore cannot be established. No patient identity was inferred from episode-number prefixes.

Ambiguous Noise is a defensible **candidate episode-level QRS-unreliable proxy**, with the limitations below. That semantic suitability does not remedy missing independent-subject evidence. Ambiguous ECG and real-world ambiguous-QRS episodes are not automatically reliable usable controls. No primary cohort or permanent mapping was created.

## Archive and source scope

- Local archive: `backend/training7/SEU-AM-ECG-main.zip`.
- Compressed size: **52,668,964 bytes** (approximately **50.23 MiB**); uncompressed member total **57,279,935 bytes**.
- Archive SHA-256: `610b923280f6a775e83a69028ba022ec6c0027a9d6ef553e33cac740cf6c30f5`.
- ZIP comment identifies commit `3badbdf73e30ba9850ce33fdbf3703b020ff7fe6`. The official GitHub main reference matched this commit during the check on 2026-09-15.
- One outer folder, `SEU-AM-ECG-main/`, containing `README.md`, `LICENSE`, `.gitignore`, an empty `sim_artifact.py`, filesystem metadata, and `seu_am_ecg/` with four subset folders.
- **14,770 files:** 5,638 `.hea`, 5,638 `.dat`, 3,484 `.atr`, four `RECORDS` indexes, and six other root/filesystem files. No patient-mapping CSV/TXT, source-recording index, or included paper/supplement was found in the archive inventory. `RECORDS` lists episode names only.

Primary source text was the included README, especially Methods and Data Description. The [official repository README](https://github.com/mato00/SEU-AM-ECG/blob/3badbdf73e30ba9850ce33fdbf3703b020ff7fe6/README.md) and current repository inventory were checked because patient grouping and exact target interpretation are critical. The repository exposes the same release, without additional mapping documentation.

A bounded check located the official PN-QRS preprint citation, DOI `10.36227/techrxiv.21431673.v1`, and its [one-page TechRxiv abstract/cover](https://d197for5662m48.cloudfront.net/documents/publicationstatus/165673/preprint_pdf/7a1591c9b0759d6c81c949b3c00afa2c.pdf). Full text/supplement could not be retrieved through the official DOI/API checks. No third-party full-text copy or unrelated paper was used to fill that gap. No patient mapping was established by the accessible official material. Further searching was stopped once the primary grouping failure was clear.

## Released subsets, counts and provisional roles

Counts below come from ZIP entries and the four `RECORDS` files, not waveform decoding. Each index contains unique names and matches its folder's header stems exactly; data/header counts agree.

| Source subset / folder | Released episodes | Data/header pairs | Beat annotation files | Provenance | Proposed role |
| --- | ---: | ---: | ---: | --- | --- |
| Ambiguous noise / `am_noise` | **2,154** | 2,154 | **0** | Real-world wearable source | Semantic candidate for QRS-unreliable, but not qualified for primary independent-subject validation |
| Ambiguous ECG / `am_ecg` | **523** | 523 | 523 | Real-world wearable source | **C: boundary/stress case**; not automatically QRS-usable or unreliable |
| Real-world ambiguous QRS-complex / `am_artifact_rw` | **960** | 960 | 960 | Real-world wearable source | **C: event-level ambiguity/stress**, not a whole-window positive or guaranteed usable control |
| Simulated ambiguous QRS-complex / `am_artifact_s` | **2,001** | 2,001 | 2,001 | Synthetic, based on CPSC2019 training data | Secondary synthetic robustness only; exclude from primary replication |
| Original CPSC2019 training set mentioned in README | **Not present as a separate subset in this ZIP** | — | — | External source/derivation material | Exclude from the new independently collected SEU primary cohort |

**Release discrepancy:** the README states **1,083** real-world ambiguous-QRS episodes, but both the actual files and their index contain **960**, a difference of 123. This was not repaired or silently replaced with the documented count. The other three released subset counts match the README. Total released episodes: **5,638**.

The simulated-data exception must be retained despite the README's broad introductory description of the patient collection. Its Methods and Data Description explicitly identify the separate synthetic/CPSC provenance. The announced simulation script is **zero bytes** in this archive; it supplies no executable provenance or episode-to-parent mapping.

## Target meaning, label extent and controls

The README describes the severe-noise side as:

> data considered too noisy to be identified as ECGs

It also explicitly includes:

> invalid noises containing sporatic QRS-complexes

These source phrases support an **invalid/no-longer-reliably-interpretable ECG episode** concept, not merely mild noise with assured QRS usability. Sporadic QRS-like or recognizable complexes can remain: do not strengthen this into a claim that every QRS is absent or that all samples contain no cardiac information. Mapping this concept to QRS unreliability is a scientific proxy judgment, not identity with the BUT-QDB C3 annotation protocol.

**Whole-episode scope:** the release describes ten-second episodes organized into categories, and sampled noise headers label their records `Real-world Noise`. Thus the noise category belongs to the released episode rather than an isolated `|` event. There are no `.atr` files in the noise folder. The absence of beat annotations is an observed packaging fact, not an independent demonstration that every possible QRS is unidentifiable. No finer within-episode quality mask or time-resolved severity guarantee is supplied.

**Ambiguous ECG:** the source describes episodes reconsidered as ECG during manual checking of automatically screened noise. That distinguishes them from invalid non-ECG, but does not promise that all QRS throughout each episode are reliably identifiable. They are appropriate boundary/stress candidates; whole-window usable-control status remains unproven.

**Real-world ambiguous QRS:** this is ambiguity of individual beat-like events, represented alongside certain QRS annotations. It cannot automatically make a whole ten-second episode unusable, and the presence of certain beats cannot certify whole-window usability. Preserve it as event-ambiguity stress material.

The README uses `N` for **all certain QRS**, not as proof of normal rhythm or clean signal, and `|` for ambiguous events. No separately documented clean/normal real-world control subset is present. Counts of positive subjects with usable controls, positive-only subjects, or shared source sessions are **unavailable**, not zero. No controls were manufactured from unlabeled time or absence of a noise label.

## Duration, rate and physical format

The source declares all released episodes standardized to **10 seconds at 500 Hz** in WFDB format. Exactly **six distinct headers** were inspected: three noise headers and three potential comparison/stress headers, selected deterministically by sorted filename position. No waveform samples or beat annotation arrays were read.

Every sampled header specifies **one channel, 500 Hz, 5,000 samples, WFDB format 16, mV, and channel name `x`**. Therefore its calculated duration is **5,000 / 500 = 10 seconds**. The signal is stored as signed 16-bit data; the anatomical lead name is not documented by `x`. ADC resolution is 16 bits and ADC zero is 0 in these six headers; the separately encoded conversion baseline varies by record.

| Inspected header | Subset | Gain (digital units/mV) | Conversion baseline | Header comment |
| --- | --- | ---: | ---: | --- |
| `rw_noise_0001.hea` | Noise | 139.1309161746147 | -285343 | Real-world Noise |
| `rw_noise_1078.hea` | Noise | 16.614269645141903 | -35783 | Real-world Noise |
| `rw_noise_2154.hea` | Noise | 13.38070110560798 | -27902 | Real-world Noise |
| `am_ecg_0001.hea` | Ambiguous ECG | 117.85667758702681 | -232057 | Ambiguous ECG |
| `am_ecg_0523.hea` | Ambiguous ECG | 25.203073636710855 | -26483 | Ambiguous ECG |
| `rw_am_qrs_0001.hea` | Real-world ambiguous QRS | 8352.36220472441 | 1177 | QRS-like artifacts in real world |

All **5,638** data members are **10,000 bytes**, consistent with 5,000 one-channel 16-bit samples. This is a directory-size consistency check, not an exhaustive header or waveform audit. No duration/rate variation was observed in the six sampled headers; no population header distribution was computed. Synthetic headers were not additionally opened; their nominal duration/rate is source-declared, with the same payload-size consistency. Any later authorized reader must honor each record's actual gain/baseline and sampling rate. Nothing was resampled, normalized or repaired here.

## Critical grouping result

**Grouping level D — no usable individual/source-recording grouping information established.**

The source describes 24-hour wearable recordings from 200 patients, aged 18–80 with arrhythmia history. It does not publish a convention connecting an episode number to a patient or parent recording. The archive inventory contains no mapping file. `RECORDS` entries such as `rw_noise_1646` identify episodes; sampled header comments identify categories only. Neither `rw_noise_`, `am_ecg_`, nor a shared numeric suffix is an authoritative patient key.

The 200-person source population cannot be counted as 200 released positive contributors. **Independent positive-subject count: unknown. At least six independent positive subjects: not established.** Positive windows per subject (minimum/median/maximum), positive-only subject count, and same-subject/session control count are consequently **not computable**. No subject-count calculation was attempted without a defensible key. This alone fails the primary Step-7A.2 requirement, even if every noise episode were accepted semantically.

This bounded check does not prove every uninspected header lacks any extra comment; none of the six permitted header samples or the inspected documentation establishes a usable grouping convention. An author-supplied episode-to-patient/source map is needed before a primary independent-subject claim could be made.

## Duplicates, derivation and review process

The existing ZIP central-directory `(uncompressed size, CRC32)` keys were compared for all **5,638 `.dat` members**, without opening waveform payloads. There were **zero repeated keys**, including across subsets. Thus no byte-identical data-payload duplicate candidates were found. This does not exclude overlapping source time, the same physiological episode serialized differently, or derivative content; those require provenance that is missing here. No bulk waveform hashing or similarity analysis occurred.

The documented simulation inserts a QRS complex from another episode, so synthetic episodes are derived and cannot add independent wearable subjects. CPSC-derived material likewise cannot serve as newly collected SEU subject evidence. The lack of exact payload duplicates does not remove those derivation concerns.

The supported annotation facts are automatic candidate screening with NaLong software, subsequent artifact-versus-QRS labeling by **two physiologists**, and retention of their disagreements as ambiguous events. The source also describes manual double-checking of screened noise episodes. It does **not** specify independent/blinded reviewer work, a reliability statistic, an adjudication protocol, or a separate reviewer count for the episode-level quality review. None is inferred. Ambiguity is intentionally retained rather than automatically resolved into a binary quality target.

## Decision, provisional mapping and integrity

| GO requirement | Finding |
| --- | --- |
| Noise sufficiently matches QRS unreliability | Reasonable candidate proxy; occasional identifiable complexes can remain |
| Relevant category applies to released episode | Supported as an episode category; not a per-sample severity guarantee |
| Duration/rate established | 10 seconds / 500 Hz documented and confirmed in six headers |
| Defensible patient/source grouping | **Not established — critical failure** |
| At least six positive subjects | **Unknown — cannot meet requirement** |
| Suitable same-subject usable comparisons | **Not established**; available ambiguous subsets are not automatic controls |
| No model-dependent selection | Confirmed; no inference, SQIs or signal inspection |
| Real-world primary candidates only | Noise/ambiguous real-world subsets separated from synthetic material |

Provisional role only: **real-world Ambiguous Noise → candidate external QRS-unreliable proxy after patient mapping qualification**; **Ambiguous ECG and real-world ambiguous QRS → secondary boundary/stress cohorts**; **simulated/CPSC-derived records → exclude from primary replication**. No complete primary positive/control mapping is approved, and no final subjects or episodes were selected for model evaluation.

The original ZIP remained unchanged. The four models were hashed for integrity only and match their frozen expectations:

| Frozen model | SHA-256 |
| --- | --- |
| `stage7a-qrs-usability-logistic-research.json` | `959d1ab3b15de391337868e3100960d9f5e6ecafdc6ca876f50cc09c6c00aabb` |
| `butqdb-sqi-v2-research.json` | `a9d48b84d990ace0f4fb7ffed8ce46d9ab35f657baeba53d22dbbe36e80e4794` |
| `challenge2017-noise-sqi-v1.json` | `9545f4be65d4ed9364c5731b3229f9f38cecb4bceccc4f3436fe09dea056a82a` |
| `challenge2011-sqi-v2-research.json` | `0bd124699f36425d8a5fbf2847a8c3a01c7f38454b79c88df5720e9858d5d031` |

Created only this report. No previous research artifact or model/runtime file was modified. **0 model inference; 0 SQIs; 0 training; 0 recalibration; 0 threshold changes; 0 Stage-0 changes; 0 runtime/UI changes; 0 waveform decoding.** No Stage B, new dataset download or frozen external evaluation. **Stopped after preflight.**
