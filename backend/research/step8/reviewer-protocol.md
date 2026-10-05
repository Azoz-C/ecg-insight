# Independent ECG review: participant instructions

Protocol version 1. This is a research annotation task. It does not produce clinical advice or patient diagnoses.

## Your task

Assess whether QRS complexes can be identified reliably **throughout each ten-second interval** in the displayed raw ECG. Review every part of the interval, using the time zoom and the labeled amplitude scale. The display preserves the original samples. Its amplitude axis is autoscaled; low displayed or measured amplitude alone does not determine the answer.

- **Readable throughout:** you can reliably identify QRS complexes throughout the interval.
- **Unreadable in some or all of the interval:** corruption or inadequate signal information prevents reliable QRS identification in any part of the interval. A readable portion does not make the entire interval readable.
- **Uncertain:** you cannot confidently distinguish readability from unreadability. Retain uncertainty; do not guess a binary label.

Readability is separate from rhythm normality and detailed morphology. Unusual rhythms, inverted polarity, low amplitude or an absence of beats are not, by themselves, evidence of signal corruption. If physiology and corruption cannot be distinguished, record uncertainty and explain the ambiguity. Do not infer a diagnosis for this task.

Mark contamination or uncertain intervals in seconds within 0–10, using a list such as `[[2.1,3.4],[8,9]]`. State in the notes whether each marked interval represents definite corruption or uncertainty. Leave the interval list empty only when no such interval is identified or when you cannot localize it; explain the latter in the notes. Assess optional morphology only when QRS complexes are readable, otherwise choose “QRS not readable” or leave it unassessed.

## Independence and blinding

Use only your assigned packet and the raw-waveform controls. Do not consult another reviewer's responses, an automated ECG interpretation, model predictions, a source answer key, or a beat detector. Do not search for the original case identity. Tell the study custodian if you have already seen answers or predictions for this packet, or encounter an accidental disclosure. The custodian will decide whether a different reviewer or documented restart is needed.

R1 and R2 each complete the whole packet independently before adjudication begins. Do not discuss individual cases until both independent response files have been preserved. The adjudicator is a third qualified person; adjudication may consider the preserved disagreements afterward, with a recorded rationale. Unresolved cases may remain uncertain.

## Using the packet

1. Unzip your assigned ZIP and open `index.html` locally. No server or account is required.
2. Enter the exact project person ID supplied by the custodian. R1/R2 are assignment slots, not person identities.
3. Inspect the raw waveform and its time/amplitude axes. Use zoom as needed; the full ten-second interval remains the target.
4. Choose a response, mark intervals and add notes. You may work in several sessions and take breaks. Save JSON backups regularly and at the end of each session.
5. Check the independence statement only after you have reviewed independently. Export your response JSON and return it privately to the custodian. Do not send your answers to the other reviewer.

Browser storage is a convenience, not the study record. Keep the exported JSON. Use the same computer/browser and reviewer identity to resume; if local state is lost, contact the custodian before repeating or reconstructing answers. Blank answers are rejected as incomplete. Keep earlier exports when correcting a submission; the custodian imports a new version without overwriting the original.

## Workload and questions

For a 400-window packet, 30–60 seconds per case corresponds to approximately **3.3–6.7 hours per reviewer**, before onboarding, breaks and difficult cases. This is a planning estimate, not a time limit. Adjudicator workload depends on the disagreements.

Raise operational questions with the custodian without sharing case answers with the other reviewer. Protocol changes must be recorded and agreed before applying them; do not silently change the target midway through a packet.
