# Step 7A.2a — VitalDB Noise-interval semantics

**NO-GO — authoritative Noise interval semantics remain unresolved**

No explicit, source-backed conversion from the released `rhythm_label=Noise` rows to continuous expert-ground-truth start/end intervals was found in the sources checked. Author-provided display code is available, and a separate detector notebook produces explicit interval markers, but neither establishes the released CSV serialization semantics. VitalDB should remain excluded as **direct Stage-A interval ground truth** pending an authoritative conversion rule or interval export. This does not reject its clinical Noise definition.

## Sources checked

- Reused the [Step-7A.2 report](step7a2-vitaldb-preflight.md) and [results](../backend/research/results/step7a2-vitaldb-preflight.json), including their verified local README/metadata findings. No annotation files or counts were rescanned.
- Official [repository README](https://github.com/vitaldb/arrdb/blob/59b7722674e76592900cb8131d25337f2dd084b8/README.md), repository root and `LabelFile` directory inventory.
- Official [UsageNote.ipynb](https://github.com/vitaldb/arrdb/blob/59b7722674e76592900cb8131d25337f2dd084b8/UsageNote.ipynb), [webviewer.py](https://github.com/vitaldb/arrdb/blob/59b7722674e76592900cb8131d25337f2dd084b8/webviewer.py), and [Vital_beat_noise_detection.ipynb](https://github.com/vitaldb/arrdb/blob/59b7722674e76592900cb8131d25337f2dd084b8/Vital_beat_noise_detection.ipynb). Only source text was analyzed; no code, notebook cell or filter was executed.
- The official repository issue listing: its sole returned issue concerns dataset redistribution and has no comments; it provides no interval clarification. No comments were posted or authors contacted.
- Official [PhysioNet publication/documentation, version 1.0.0](https://www.physionet.org/content/vitaldb-arrhythmia/1.0.0/), DOI `10.13026/axd6-wm13`. The page links the same usage/detection notebooks and provides no additional interval serialization procedure. No broader literature search or unrelated dataset inspection was performed.

GitHub source snapshot: commit **`59b7722674e76592900cb8131d25337f2dd084b8`**, inspected 2026-09-15. Notebook cell indices below are zero-based, and line numbers are within the cell's source. Python file lines are ordinary one-based lines.

## Findings by question

**1. Continuous Noise interval rule: not established.** The checked documentation does not specify persistence until the next label, first/last-row boundaries, gap thresholds, forward filling, endpoint inclusion, or handling of blank rows as the ground-truth interpretation. A plotting convention cannot supply those missing semantics.

**2. Noise timestamps: undefined as interval endpoints.** Documentation defines `time_second` for R-peaks but says Noise has no beat annotations. It does not resolve whether Noise timestamps represent boundaries, state changes or other points. [Source](https://www.physionet.org/content/vitaldb-arrhythmia/1.0.0/)

**3. StartN/EndN: generic poor-quality boundaries, not established Noise boundaries.** Category **B** best matches the column definitions: quality markers accompany a flag covering excessive noise/poor quality. Their exact correspondence to severe Noise is unspecified. This conclusion uses documentation, not merely observed row patterns. [Source](https://www.physionet.org/content/vitaldb-arrhythmia/1.0.0/)

**4. Official code distinguishes display from detector output.**

| Official location | What the code does | Evidentiary role |
| --- | --- | --- |
| `UsageNote.ipynb`, cell 7, lines 69–82; repeated in cell 11, lines 85–98 | Drops blank rhythm labels, starts blocks when the remaining label changes, and draws arrows between each block's earliest/latest timestamp, clipped to the displayed range. | Explicitly a plotting tutorial. No statement makes these arrows supervised-ground-truth boundaries. |
| `UsageNote.ipynb`, cell 7, lines 33–53; cell 11, lines 50–68 | Groups True quality-flag points separated by at most two seconds, then shades each multi-point group's first-to-last timestamp. | Display heuristic for generic poor quality; not a documented Noise reconstruction rule. |
| `webviewer.py`, lines 112–139 | Filters the selected rhythm and creates navigation starts after gaps greater than one second; displays a fixed 12-second view. | UI navigation, not full interval reconstruction or evaluation. |
| `webviewer.py`, lines 64–68 | Shades from the minimum to maximum True-flag timestamp inside the displayed window. | Another display convention, differing from the notebook's two-second grouping. |
| `Vital_beat_noise_detection.ipynb`, cells 3–4 | Runs a custom detector, reads its newly created `BEAT_NOISE` track, subtracts file origin from timestamps, then pairs `Noise_start<ID>` with `Noise_end<ID>` by matching suffix. | Explicit interval parsing for **algorithm-produced detector events**, followed by plotting. It is not a decoder for the released expert `rhythm_label` CSV rows. |

These locations are linked in the source list above. The detection notebook imports a custom locally added `pyvital` filter; the inspected repository does not expose that filter's implementation or a mapping from its event markers to the released consensus CSV. No inspected code path was identified as the expert-annotation export or official supervised evaluation interval decoder. The different display conventions must not be elevated into ground-truth semantics.

**5. Published Noise duration: no authoritative reproduction path identified.** The source reports **67,734 seconds**, without a corresponding CSV reconstruction procedure. **Published duration exists, but interval serialization rule remains undocumented.** No heuristic was tried against that total. [Published table](https://www.physionet.org/content/vitaldb-arrhythmia/1.0.0/)

**6. Tiny confirmation: not performed.** The prerequisite—an authoritative rule for the released CSV—was not met. Zero annotation files were processed in this step, and no eligibility counts were recomputed.

## Missing evidence and disposition

Required evidence is an author-specified start/end rule for the released Noise rows, including blank rows, boundaries between rhythms, endpoint conventions, gaps and the relationship to generic quality markers; alternatively, an official continuous interval export would suffice. Neither visualization output nor newly computed noise detection supplies that evidence.

The existing CSV timestamps therefore cannot safely certify that every instant of a proposed ten-second window has the expert Noise state. Keep VitalDB excluded from **direct frozen Stage-7A external ground-truth validation** for now. No alternate dataset search or next experiment was started.

## Protection and work limits

The four models were rehashed against the saved Step-7A.2 expectations and remained unchanged:

| Model | SHA-256 |
| --- | --- |
| `stage7a-qrs-usability-logistic-research.json` | `959d1ab3b15de391337868e3100960d9f5e6ecafdc6ca876f50cc09c6c00aabb` |
| `butqdb-sqi-v2-research.json` | `a9d48b84d990ace0f4fb7ffed8ce46d9ab35f657baeba53d22dbbe36e80e4794` |
| `challenge2017-noise-sqi-v1.json` | `9545f4be65d4ed9364c5731b3229f9f38cecb4bceccc4f3436fe09dea056a82a` |
| `challenge2011-sqi-v2-research.json` | `0bd124699f36425d8a5fbf2847a8c3a01c7f38454b79c88df5720e9858d5d031` |

Previous Step-7A.2 outputs also remained unchanged: report SHA-256 `77877ce0c81ea3c9623b7285fb571d103041b898326f542f3f3828d45f82b0af`; JSON SHA-256 `1cbca45ffb9ab0fe975dcc1e821d16683b671f04e285d9b34ecd5b7471d0a669`.

Created only this Markdown report. **0 model inference; 0 SQIs; 0 ECG waveform downloads; 0 retraining; 0 package installations; 0 runtime/UI changes.** Previous artifacts were not modified. Stopped after Step 7A.2a.
