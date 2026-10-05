# Priority #1 — signal-validity-aware measurements

## Architecture trace (inspected before implementation)

Production upload is FastAPI `app/main.py`: UTF-8 CSV/TXT →
`processing/preprocessing.py::parse_table` → `importing.py::configure_import`.
The user selects one signal column; other columns remain in `original-upload.txt`
and are re-read when the active channel changes. There is no multilead fusion.
Calibration is applied to the selected array. `prepare_signal` rejects records
under three seconds, more than 2% nonfinite samples, nonfinite edge samples, or
nonfinite runs over 100 ms. Accepted nonfinite values are linearly interpolated
for legacy processing; original nonfinite samples survive in the raw NPZ array.
Before this change, interpolation had a warning but no measurement provenance.

Timestamp import requires finite, strictly increasing times, rejects irregularity
over its existing 1% rule, and uses a uniform sample grid without resampling.
Accepted jitter and manual rate override are explicitly reported. There is no
validated timestamp-gap reconstruction path; this work must not create one.

`processing/pipeline.py::analyze` runs `prepare_signal` → `filter_signal`
(existing SciPy zero-phase filters) → `detect_r_peaks` → `rhythm_metrics` →
`segment_beats` → `detect_events`. Input SQIs and research quality models are a
separate call. The existing `quality/validity.py` describes quality-assessment
support, including constant-input handling; it is not a per-sample provenance
timeline and must not become the new measurement gate.

Existing rhythm formulas provide mean/median/min/max instantaneous HR,
mean/median RR, SDRR, CV, RMSSD, interval counts and short/long interval counts.
They already exclude RR outside 250–2500 ms; SDNN is always unavailable without
validated NN labels. Beat windows provide R amplitude, neighboring RR, local HR,
template correlation, complete-window count and amplitude SD. Event heuristics
consume those results. No landmarks or diagnostic classifier are implemented.

Selections currently restrict whole-record detected beats to inclusive time
bounds, recompute RR statistics, and evaluate input quality on the selected
sample slice. They do not refilter the selection. Comparisons call the same
selection function. Frontend `workspace.tsx`, `analysis-tabs.tsx`,
`segment-panel.tsx`, `compare-panel.tsx`, and recording history consume the API.
`report.tsx` renders the print/Save-as-PDF report. There is no separate report
service. `ai/context.py::build_context` constructs recording, selection, beat,
comparison and event evidence for the assistant; providers are configured
separately.

Results are persisted: immutable revision JSON and NPZ files plus SQLite
metadata (`storage.py`). Legacy JSON therefore needs an explicit unknown
provenance presentation. Reconfiguration re-reads original source, reruns
analysis, creates a revision, and clears annotations/selections/conversation.
Frontend selection and beat requests are revision keyed.

## Canonical provenance and origin

`processing/validity.py` and typed models implement a complete, ordered,
nonoverlapping run-length partition of the active sample grid. Intervals are
half-open `[start, end)` in original sample coordinates. Each interval stores
`state` and `source_state`; the timeline stores channel identity, sample count,
schema version and provenance. Gaps are never removed from the time axis.

States are `observed`, `interpolated`, `missing`, `invalid`, and `unknown`.
Finite source samples are observed unless explicit provenance excludes them.
The CSV parser retains lexical empty/NA/N/A/null/none markers separately from
its unchanged numeric DataFrame. Those markers establish missing samples;
nonfinite/nonnumeric numeric conversion establishes invalid samples. Direct
numeric-array NaN/Inf are invalid, not assumed absent acquisition samples.
No dropped rows or external interpolation are inferred from waveform shape.

`ConfirmedImport.source_validity` captures source provenance before calibration
and processing. `Analysis.data_validity` captures processing provenance.
The existing `prepare_signal` interpolation still runs only under its existing
acceptance rules. Exactly the nonfinite values that it fills become
`state=interpolated`; `source_state` retains missing versus invalid. Effective
state counts form a partition; source counts are a separate audit breakdown and
must not be added to effective counts. Explicit finite interpolated values also
remain excluded. There is no new interpolation/correction policy.

The measurement eligibility code has no quality-model import. Constant,
clipped-looking, noisy, low-amplitude and abnormal-rhythm **finite observed**
data stay observed. Existing quality-assessment support and warnings remain a
separate subsystem and do not gate qualified measurements.

## Qualified processing and measurements

`processing/qualified.py` processes each contiguous observed span independently
with the unchanged production filter, detector and beat-window functions. It
does not concatenate slices or pad with excluded data. The finite slice needs
no repair, so record-level import validation is not reapplied as a per-span
three-second threshold. SciPy's actual `padlen` error makes a span unavailable
with `insufficient_filter_context`, including the library detail. Other errors
are not silently swallowed. Coverage remains structural eligibility; a short
observed span can have coverage but unavailable processing.

The all-observed case reuses the exact original stages/detections. Qualified
arrays occupy the original grid; excluded and unprocessable positions are NaN
in NPZ and null in the qualified JSON display arrays. Each qualified peak has
its original sample/time, channel, span ID and per-measurement status.

**Exact RR rule:** only consecutive qualified peaks with an explicit identical
eligible-span ID and identical channel can form an RR. The last peak on one
side of any excluded interval and the first peak on the other side never form
an RR, even if both endpoints are observed. These candidates are counted as
`rr_exclusions.crosses_excluded_gap` without assigning a fabricated duration.
`rr_span_ids` aligns with the actual RR arrays. Per-beat previous/next RR and
instantaneous HR follow the same span/request boundary rule.

The pre-existing RR formulas were factored into `rhythm_from_intervals`, without
changing operations, cutoffs or tolerances. Existing HR mean/median/min/max,
RR mean/median, plausible/excluded interval counts and median-relative
short/long counts use only eligible RR. SDRR, CV and RMSSD are unavailable when
the request contains disjoint observed spans: there is no existing specified
aggregation for that condition. SDNN remains unavailable without NN labels.
No HRV metric or medical threshold was added.

R amplitudes and counts use qualified peaks. Morphology calculations and
templates operate within individual spans using the original algorithm; the
global morphology similarity/amplitude SD and combined template are unavailable
for disjoint spans. Individual beat inspection uses its own span template.
Heuristic beat/rhythm events are evaluated within spans, avoiding temporal
flags that imply beat continuity through a gap. Quality events remain separate
and do not determine eligibility. Whole-record Welch PSD has no existing
disjoint aggregation, so its qualified view is unavailable for incomplete or
unknown coverage; original PSD remains available for audit.

Selections retain the existing inclusive time selection contract, represented
internally as `[ceil(start*fs), floor(end*fs)+1)`, clamped to the source grid.
They restrict already span-processed detections, retaining original times and
span IDs, and rebuild RR within that selection. They do not refilter each tiny
selection. Filter and beat-template context may extend outside a selection but
never outside the same observed parent span. Selection event evidence must be
wholly inside the selection. This conservative selection event rule does not
change the original overlapping-event output.

## Status, coverage and compatibility

`measurement_status` maps each measured field to `complete`, `partial`, or
`unavailable`, plus machine-readable reasons. Complete means the required
structural data were available; it says nothing about diagnostic quality.
Partial values are calculable but exclusions or failed spans affect the
requested data. Unavailable scalar/count measurements are null with reasons,
never zero placeholders. An observed flat signal can legitimately have zero
detected beats and unavailable RR; zero detections is an actual count.

Coverage is `analysis_eligible_samples / requested_samples`. It is null for
unknown provenance or an empty denominator. Coverage includes channel,
provenance, requested bounds/count/duration, per-state counts and durations,
source counts, eligible count/duration, excluded count/duration and the number
of contiguous excluded intervals. Adjacent different exclusion states count as
one excluded interval. Durations of sample categories are `count/fs`;
`sample_duration` is `requested_samples/fs`, distinct from the existing
endpoint/selection duration. Both are exposed to avoid an off-by-one ambiguity.

`Analysis.measurement_schema_version=2`, `data_validity`, and `qualified` are
additive. Existing `summary`, `rhythm`, `beats`, `events`, `morphology` and
original stage arrays retain pre-qualification results. Original beats/events
gain only optional empty metadata fields. `Segment.qualified` is likewise
additive; original selection results remain alongside it. Immutable revision
JSON/NPZ persistence now includes both paths and span-specific templates.

Old JSON without qualified provenance is presented as `legacy_unknown`, with
unavailable primary measurements and unknown coverage. Reading never rewrites
archived bytes or invents coverage from old numeric results. Filter-only
reprocessing preserves unknown provenance; source reconfiguration reconstructs
it from the original uploaded table. No destructive migration is needed.

API additions include `GET /api/ecg/{id}/measurements`, qualified selectors on
summary/beat/event and detailed beat/morphology/frequency endpoints, additive
qualified display stages and viewport/selection-relative coverage in signal
responses, and qualified summary/status/coverage in history. Existing endpoints
default to original outputs for old clients. Consumers migrating to primary
qualified measurements must use the additive fields or explicit selector.

Channel changes re-read the selected source column and regenerate the timeline,
arrays, peaks, measurements and revision. Existing source-configuration reset
clears selections, annotations and conversation. Filter changes preserve source
provenance and generate new qualified results. Quality configuration refreshes
quality/event presentation without using it as structural evidence. Existing
revision keys invalidate selection/beat evidence; beat/frequency panels also
remount per revision.

## UI, report and assistant

`frontend/lib/qualified.ts` is the explicit primary-result adapter used by
`lib/api.ts`. It keeps original analytical fields separately for audit and
never falls back to them when qualified values are null. Workspace cards,
history, rhythm/beat panels, selections and comparison views use qualified
values. Values are labeled Partial where applicable; unavailable values show
Unavailable with reasons. A compact Data coverage component reports counts,
exclusions, channel and detailed statuses independently of the Quality panel.

Filtered plots use nullable qualified arrays. Display decimation retains gap
boundaries, the overview SVG breaks at nulls, and RR/HR plots use points to avoid
drawing a line across independent spans. No new overlay subsystem was built.

The existing print/Save-as-PDF report includes primary qualified measurements,
statuses, reasons, excluded duration/count, and explicit interpolation
exclusion. Selected/representative waveform coverage is separate from
whole-record measurement coverage. An audit-only expandable original-analysis
section retains the previous values without using them as primary evidence.

Assistant context includes qualified summary/rhythm/beat/morphology/events,
coverage, statuses, RR exclusion counts and selection/comparison-specific
coverage. Raw/original analytical values are removed from evidence even when
qualified measurements are unavailable. The context budget keeps essential
validity evidence or fails closed. Saved historical turns without the new
measurement schema are not fed to the provider as current evidence. Only
validity-related system guidance and deterministic demo labeling changed;
provider/model configuration and unrelated prompts did not change. No external
LLM was called for these tests.

## Files changed for Priority #1

- Backend schema/API/persistence: `models.py`, `api_models.py`, `main.py`,
  `storage.py`, `importing.py`.
- Processing: new `processing/validity.py`, new `processing/qualified.py`,
  `processing/preprocessing.py`, `processing/features.py`,
  `processing/pipeline.py`.
- Context: `ai/context.py`, validity-specific changes in `ai/providers.py`.
- UI: `types/ecg.ts`, `lib/api.ts`, new `lib/qualified.ts`, new
  `components/ecg/data-coverage.tsx`, workspace/analysis/segment/compare/viewer
  components, `components/report.tsx`, `app/recordings/page.tsx`.
- Tests: new backend `test_measurement_validity.py`, new browser
  `measurement-validity.spec.ts`, provenance-compatible spy in
  `test_importing.py`, exact historical-schema normalization and additional
  qualified assertions in `test_quality.py`.

The checkout already contained extensive Step 8 and quality/research changes.
Those edits were preserved. They are not claimed as Priority #1 changes.
The detector, filter implementation, SQIs and protected research models were
not changed for this task.

## Verification

- Final full backend suite: **303 passed**. The 20 new validity cases cover each gap
  state, multiple gaps, boundary selection, wholly excluded selections,
  insufficient peaks, numerical filter context, nonfinite NaN/+Inf/-Inf,
  channel identity, import interpolation provenance, persistence, resets,
  assistant evidence and historical unknown state. They also verify that a
  whole-record event is not presented as a selected-region finding when the
  selected RR measurement is unavailable.
- All-valid regression compares complete stage arrays, peaks and rhythm output
  exactly across several rates/polarities. The private 104,999-sample RRest
  regression retains its original tolerances and additionally compares
  qualified rhythm and every historical beat field exactly. No tolerance was
  loosened.
- Synthetic exclusions produce independent filter outputs exactly matching
  isolated-span production calls and no RR across any missing/interpolated/
  invalid interval. A channel A gap leaves channel B fully covered after
  reconfiguration.
- Backend lint, frontend type checking, frontend lint and the optimized Next.js
  production build passed. `git diff --check` passed.
- Final Chromium/Playwright suite against the production build: **20 passed**,
  including four new validity browser tests plus existing import, workspace,
  history, assistant, report and responsive-layout tests. An earlier dev-server
  run had 19 passes and one local proxy connection reset before a workspace
  loaded. The complete production-build rerun on a fresh isolated test server
  passed; no application retry workaround or timeout relaxation was added.
- The synthetic partial report was saved as PDF and visually inspected through
  its print-mode screenshot. It shows the waveform breaking at the gap,
  selected-region coverage **60.00% (30/50 samples)** separately from
  whole-record coverage **99.47% (3730/3750 samples)**, partial HR/RR,
  unavailable disjoint variability, status/reason tables, and original audit
  access. Browser tests await the rendered plot before PDF capture.
- Expected backend warnings: existing Starlette/httpx deprecations, a research
  CSV dtype warning, and original debug-statistics warnings for the new +/-Inf
  tests. They do not affect qualified outputs.

## Known limitations and explicit deferrals

1. Existing importer rejection rules remain: larger/edge nonfinite gaps and
   irregular time axes still require source repair. No absent rows or timestamp
   gaps are reconstructed, and source-provided finite interpolation is unknown
   unless explicit metadata establishes it. Accepted timestamp jitter is still
   mapped to the existing uniform grid without new resampling.
2. Zero-phase filter and detector boundaries now occur at each observed span.
   Existing same-span padding/context is used, with no new guard band. Detector
   accuracy and filter boundary performance require Priority #2 evaluation.
3. Disjoint variability/global morphology/PSD are deliberately unavailable
   instead of using a new aggregation formula. The UI preserves access to
   original results for audit, not as replacement evidence.
4. Historical provenance cannot be recovered by reading an old result. Uploaded
   sources can be explicitly reconfigured; there is no fabricated 100% fallback.
5. Coverage establishes availability only. Existing detector and event
   limitations remain; this work does not validate medical interpretations.

No detector redesign, filter tuning, new interpolation policy, arbitrary medical
thresholds, Stage-A/BUT-QDB/Challenge validity gating, native WFDB import,
landmarks, diagnosis, live acquisition, ML training or other roadmap work was
undertaken.

## Completion

**Priority #1 COMPLETE.** Source provenance persists through qualified
processing and measurement output; gap/channel/selection/reset invariants,
original-result preservation, API/UI/report/context integration and all-valid
numerical regression are verified. The known limitations above are explicitly
retained importer policies or deferred scientific validation, not silent
qualified-value fallbacks. Work stops at Priority #1.
