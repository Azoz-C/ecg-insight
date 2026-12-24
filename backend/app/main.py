import hashlib
import json
import logging
import re
import secrets
import shutil
from contextlib import asynccontextmanager
from datetime import UTC, datetime, timedelta
from threading import BoundedSemaphore
from typing import Annotated
from uuid import uuid4

import httpx
import numpy as np
from fastapi import FastAPI, File, HTTPException, Query, Request, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy import select

from app.ai.context import ContextBudgetExceeded, build_context
from app.ai.providers import SYSTEM_PROMPT, provider
from app.api_models import Health, HistoryRow, SignalPayload, UploadInspection
from app.config import settings
from app.importing import configure_import, inspect_table
from app.limits import RequestSizeLimit
from app.models import (
    Annotation,
    AssistantEvidenceProvenance,
    AssistantRequest,
    AssistantResponse,
    Beat,
    CompareRequest,
    Event,
    FilterRequest,
    ImportConfiguration,
    ImportRequest,
    ProcessingConfig,
    QualifiedMeasurements,
    Quality,
    QualityConfig,
    Recording,
    Region,
    RenameRequest,
    SavedRegion,
    Segment,
    Summary,
)
from app.processing.delineation import delineate_region
from app.processing.pipeline import analyze, analyze_segment
from app.processing.preprocessing import parse_table
from app.processing.qualified import legacy_qualified, qualify_analysis
from app.processing.validity import coverage, unknown_validity
from app.quality.evidence import QualityEvidence, assess_evidence
from app.quality.inference import research_model_state
from app.quality.migration import replace_quality
from app.quality.raw_view import load_raw_context
from app.quality.research_runtime import research_metadata
from app.sources import SyntheticSource
from app.storage import (
    RecordRow,
    UploadRow,
    compact_history,
    database,
    initialize,
    owned,
    owner_hash,
    read_analysis,
    read_arrays,
    record_directory,
    recording,
    save_analysis,
    utcnow,
)

processing_slots = BoundedSemaphore(2)


def assistant_evidence_provenance(context, result, adapter: str, created_at: str):
    context_value = context.model_dump(mode="json")
    canonical_context = json.dumps(
        context_value,
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=False,
        allow_nan=False,
    )

    if context.comparison and "a" in context.comparison:
        scope = {
            "kind": "segment_comparison",
            "segments": {
                key: {"start": context.comparison[key]["start"], "end": context.comparison[key]["end"]}
                for key in ("a", "b")
            },
        }
        coverage_inputs = [
            (
                f"segment_{key}",
                context.comparison[key].get("data_coverage"),
                context.comparison[key].get("measurement_status", {}),
            )
            for key in ("a", "b")
        ]
    elif context.comparison and context.comparison.get("previous_beat"):
        scope = {
            "kind": "beat_comparison",
            "beat_indices": [
                context.comparison["previous_beat"]["index"],
                context.comparison["current_beat"]["index"],
            ],
        }
        coverage_inputs = [("whole_recording_context", context.data_coverage, context.measurement_status)]
    elif context.selected_segment:
        scope = {
            "kind": "segment",
            "start": context.selected_segment["start"],
            "end": context.selected_segment["end"],
        }
        coverage_inputs = [
            (
                "selected_segment",
                context.selected_segment.get("data_coverage"),
                context.selected_segment.get("measurement_status", {}),
            )
        ]
    elif context.selected_beat:
        scope = {"kind": "beat", "beat_index": context.selected_beat.index}
        coverage_inputs = [("whole_recording_context", context.data_coverage, context.measurement_status)]
    else:
        scope = {"kind": "whole_recording"}
        coverage_inputs = [("whole_recording", context.data_coverage, context.measurement_status)]

    coverage_summaries = []
    for label, coverage_data, statuses in coverage_inputs:
        coverage_data = (
            coverage_data.model_dump(mode="json")
            if hasattr(coverage_data, "model_dump")
            else (coverage_data or {})
        )
        status_values = {
            key: value.model_dump(mode="json") if hasattr(value, "model_dump") else value
            for key, value in (statuses or {}).items()
        }
        coverage_summaries.append(
            {
                "scope": label,
                "provenance": coverage_data.get("provenance", "unknown"),
                "analysis_eligible_fraction": coverage_data.get("analysis_eligible_fraction"),
                "excluded_duration": coverage_data.get("excluded_duration"),
                "measurement_status": status_values,
            }
        )

    uses_chat_adapter = adapter in ("OpenAICompatibleProvider", "GeminiProvider")
    return AssistantEvidenceProvenance(
        schema_version=1,
        recording_revision=context.revision,
        measurement_schema_version=2,
        scope=scope,
        context_sha256=hashlib.sha256(canonical_context.encode("utf-8")).hexdigest(),
        context_storage="hash_only",
        replayability="requires_revision_and_matching_context_builder",
        coverage_summaries=coverage_summaries,
        provider=result.provider,
        adapter=adapter,
        model=settings.ai_model if uses_chat_adapter else None,
        system_prompt_sha256=(
            hashlib.sha256(SYSTEM_PROMPT.encode("utf-8")).hexdigest() if uses_chat_adapter else None
        ),
        model_response_received=uses_chat_adapter and result.provider == settings.ai_provider,
        created_at=created_at,
    )


@asynccontextmanager
async def lifespan(app: FastAPI):
    initialize()
    # Expire abandoned mapping uploads after a day; recordings remain until explicitly deleted.
    with database() as db:
        cutoff = (datetime.now(UTC) - timedelta(days=1)).isoformat()
        for upload in db.scalars(select(UploadRow).where(UploadRow.created_at < cutoff)):
            (settings.data_dir / f"upload-{upload.id}.txt").unlink(missing_ok=True)
            db.delete(upload)
    yield


app = FastAPI(title="ECG Insight", version="0.1.0", lifespan=lifespan)
app.add_middleware(RequestSizeLimit)
origins = settings.allowed_origins.split(",")
app.add_middleware(
    CORSMiddleware,
    allow_origins=origins,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PATCH", "DELETE"],
    allow_headers=["Content-Type"],
)


@app.middleware("http")
async def browser_session(request: Request, call_next):
    origin = request.headers.get("origin")
    if request.method in ("POST", "PATCH", "DELETE") and origin and origin not in origins:
        return JSONResponse({"detail": "This origin is not allowed to modify ECG sessions."}, status_code=403)
    token = request.cookies.get("ecg_session")
    fresh = token is None or not re.fullmatch(r"[A-Za-z0-9_-]{43}", token)
    if fresh:
        token = secrets.token_urlsafe(32)
    request.state.owner = owner_hash(token)
    response = await call_next(request)
    if fresh:
        response.set_cookie(
            "ecg_session",
            token,
            httponly=True,
            samesite="strict",
            secure=settings.cookie_secure,
            max_age=60 * 60 * 24 * 90,
        )
    response.headers["Cache-Control"] = "no-store"
    response.headers["X-Content-Type-Options"] = "nosniff"
    return response


@app.exception_handler(ValueError)
async def value_error(request, exc):
    return JSONResponse({"detail": str(exc)}, status_code=422)


@app.get("/api/health", response_model=Health)
def health():
    configured = (
        settings.ai_provider == "demo"
        or settings.ai_provider == "local"
        and bool(settings.ai_model)
        or settings.ai_provider == "openai"
        and bool(settings.ai_model)
        and bool(settings.openai_api_key)
        or settings.ai_provider == "gemini"
        and bool(settings.ai_model)
        and bool(settings.gemini_api_key)
    )
    return Health(
        status="ok",
        ai_provider=settings.ai_provider,
        ai_configured=configured,
        max_upload_mb=settings.max_upload_mb,
    )


@app.get("/api/ecg", response_model=list[HistoryRow])
def history(request: Request):
    with database() as db:
        return [
            compact_history(row)
            for row in db.scalars(
                select(RecordRow)
                .where(RecordRow.owner == request.state.owner)
                .order_by(RecordRow.created_at.desc())
            )
        ]


@app.get("/api/quality/methods")
def quality_methods():
    metadata = research_metadata(research_model_state("qdb"), research_model_state("challenge2017"))
    return {
        "feature_version": "ecg-sqi-v2.0",
        "model_status": "research_experimental",
        "model_metadata": metadata,
        "assessment": "input",
        "probability_meter_enabled": False,
        "limitation": metadata["info"],
    }


@app.post("/api/ecg/{record_id}/quality", response_model=Recording)
def configure_quality(record_id: str, payload: QualityConfig, request: Request):
    with database() as db:
        row = owned(db, record_id, request.state.owner)
        arrays = read_arrays(row)
        with processing_slots:
            analysis = replace_quality(read_analysis(row), arrays["raw"], payload)
            analysis.qualified = (
                qualify_analysis(analysis, arrays) if analysis.data_validity else legacy_qualified(analysis)
            )
        arrays["quality_analysis_signal"] = arrays["raw"].copy()
        save_analysis(row, analysis, arrays)
        row.conversation = []
        return recording(row)


@app.get("/api/ecg/{record_id}/quality", response_model=Quality)
def get_quality(record_id: str, request: Request):
    with database() as db:
        return read_analysis(owned(db, record_id, request.state.owner)).quality


@app.get("/api/ecg/{record_id}/quality/evidence", response_model=QualityEvidence)
def get_quality_evidence(
    record_id: str,
    request: Request,
    start_sample: int = Query(0, ge=0),
    end_sample: int | None = Query(None, gt=0),
):
    """Read-only evidence for this immutable analysis revision, on its original sample grid."""
    with database() as db:
        row = owned(db, record_id, request.state.owner)
        analysis = read_analysis(row)
        try:
            with processing_slots:
                raw = load_raw_context(
                    record_directory(row.id) / f"{row.revision}.npz",
                    analysis.summary.sampling_rate,
                    start_sample,
                    end_sample,
                )
                return assess_evidence(
                    raw,
                    analysis.summary.sampling_rate,
                    analysis.data_validity,
                    analysis.quality.config,
                    row.id,
                    analysis.revision,
                    start_sample,
                    end_sample,
                    analysis.import_configuration.sampling_rate_source if analysis.import_configuration else None,
                )
        except ValueError as exc:
            raise HTTPException(422, str(exc)) from exc


@app.post("/api/ecg/upload", response_model=UploadInspection)
def upload(request: Request, file: Annotated[UploadFile, File()]):
    filename = (file.filename or "recording.csv").replace("\\", "/").split("/")[-1][:160]
    if not filename.lower().endswith((".csv", ".txt")):
        raise HTTPException(415, "Choose a CSV or TXT ECG file.")
    content = file.file.read(settings.max_upload_mb * 1024 * 1024 + 1)
    if len(content) > settings.max_upload_mb * 1024 * 1024:
        raise HTTPException(413, f"File exceeds the {settings.max_upload_mb} MB limit.")
    frame = parse_table(content, settings.max_samples)
    upload_id = str(uuid4())
    (settings.data_dir / f"upload-{upload_id}.txt").write_bytes(content)
    with database() as db:
        db.add(UploadRow(id=upload_id, owner=request.state.owner, filename=filename, created_at=utcnow()))
    return inspect_table(frame, upload_id, filename)


@app.get("/api/ecg/uploads/{upload_id}/inspection", response_model=UploadInspection)
def inspect_upload(upload_id: str, request: Request, preview_fs: float | None = Query(None, ge=50, le=10000)):
    with database() as db:
        row = db.scalar(
            select(UploadRow).where(UploadRow.id == upload_id, UploadRow.owner == request.state.owner)
        )
        if row is None:
            raise HTTPException(404, "Upload not found in this browser session.")
        content = (settings.data_dir / f"upload-{row.id}.txt").read_bytes()
        return inspect_table(parse_table(content, settings.max_samples), row.id, row.filename, preview_fs)


@app.get("/api/ecg/{record_id}/inspection", response_model=UploadInspection)
def inspect_record(record_id: str, request: Request, preview_fs: float | None = Query(None, ge=50, le=10000)):
    with database() as db:
        row = owned(db, record_id, request.state.owner)
        path = record_directory(row.id) / "original-upload.txt"
        if not path.exists():
            raise HTTPException(422, "This recording has no uploaded source file to reconfigure.")
        return inspect_table(
            parse_table(path.read_bytes(), settings.max_samples), row.id, row.filename, preview_fs
        )


def new_record(
    owner,
    filename,
    raw,
    fs,
    units,
    source_units,
    source,
    source_bytes=None,
    import_notes=None,
    import_configuration=None,
):
    config = ProcessingConfig(highcut=min(40, fs * 0.4))
    with processing_slots:
        result, arrays = analyze(
            raw,
            fs,
            config,
            units == "mV",
            data_validity=import_configuration.source_validity if import_configuration else None,
        )
    result.warnings = (import_notes or []) + result.warnings
    result.import_configuration = import_configuration
    if import_configuration:
        result.summary.duration = import_configuration.duration
        result.qualified.summary.duration = import_configuration.duration
        result.qualified.coverage.requested_duration = import_configuration.duration
    row = RecordRow(
        id=str(uuid4()),
        owner=owner,
        filename=filename,
        created_at=utcnow(),
        units=units,
        source_units=source_units,
        source=source,
        status="ready",
        annotations=[],
        regions={},
        conversation=[],
    )
    save_analysis(row, result, arrays)
    if source_bytes is not None:
        (record_directory(row.id) / "original-upload.txt").write_bytes(source_bytes)
    with database() as db:
        db.add(row)
        db.flush()
        return recording(row)


@app.post("/api/ecg/analyze", response_model=Recording)
def import_ecg(payload: ImportRequest, request: Request):
    with database() as db:
        upload = db.scalar(
            select(UploadRow).where(UploadRow.id == payload.upload_id, UploadRow.owner == request.state.owner)
        )
        if upload is None:
            raise HTTPException(404, "Upload not found in this browser session. Upload the file again.")
        content = (settings.data_dir / f"upload-{upload.id}.txt").read_bytes()
        filename = upload.filename
    frame = parse_table(content, settings.max_samples)
    raw, units, notes, confirmed = configure_import(frame, payload)
    result = new_record(
        request.state.owner,
        filename,
        raw,
        confirmed.sampling_rate,
        units,
        payload.units,
        "Uploaded ECG",
        content,
        notes,
        confirmed,
    )
    with database() as db:
        upload = db.get(UploadRow, payload.upload_id)
        if upload:
            db.delete(upload)
    (settings.data_dir / f"upload-{payload.upload_id}.txt").unlink(missing_ok=True)
    return result


@app.post("/api/ecg/{record_id}/configure", response_model=Recording)
def reconfigure(record_id: str, payload: ImportConfiguration, request: Request):
    with database() as db:
        row = owned(db, record_id, request.state.owner)
        path = record_directory(row.id) / "original-upload.txt"
        if not path.exists():
            raise HTTPException(422, "This recording has no uploaded source file to reconfigure.")
        raw, units, notes, confirmed = configure_import(
            parse_table(path.read_bytes(), settings.max_samples), payload
        )
        previous = read_analysis(row)
        quality_config = previous.quality.config.model_copy(deep=True)
        if units != row.units:
            quality_config.acquisition_min = quality_config.acquisition_max = (
                quality_config.amplitude_resolution
            ) = None
        config = previous.processing_config.model_copy(deep=True)
        # Retain compatible filter settings; report any Nyquist-related adjustment.
        if config.highcut >= confirmed.sampling_rate / 2:
            config.highcut = confirmed.sampling_rate * 0.4
            config.lowcut = min(config.lowcut, config.highcut / 2)
            notes.append(
                f"Low-pass cutoff adjusted to {config.highcut:g} Hz for the confirmed sampling rate."
            )
        if config.notch_enabled and config.notch_frequency >= confirmed.sampling_rate / 2:
            config.notch_enabled = False
            notes.append("Notch disabled because its frequency reaches the new Nyquist limit.")
        with processing_slots:
            analysis, arrays = analyze(
                raw, confirmed.sampling_rate, config, units == "mV", quality_config, confirmed.source_validity
            )
        analysis.import_configuration = confirmed
        analysis.summary.duration = confirmed.duration
        analysis.qualified.summary.duration = confirmed.duration
        analysis.qualified.coverage.requested_duration = confirmed.duration
        analysis.warnings = notes + analysis.warnings
        row.units, row.source_units = units, payload.units
        # Old time/beat references are invalid under the new import configuration.
        row.annotations, row.regions, row.conversation = [], {}, []
        save_analysis(row, analysis, arrays)
        return recording(row)


@app.post("/api/ecg/demo", response_model=Recording)
def demo(request: Request):
    raw, fs = SyntheticSource().read()
    return new_record(request.state.owner, "Synthetic ECG Demo", raw, fs, "mV", "mV", "Synthetic ECG Demo")


@app.post("/api/ecg/filter", response_model=Recording)
def reprocess(payload: FilterRequest, request: Request):
    with database() as db:
        row = owned(db, payload.recording_id, request.state.owner)
        prior = read_analysis(row)
        arrays = read_arrays(row)
        with processing_slots:
            analysis, arrays = analyze(
                arrays["raw"],
                prior.summary.sampling_rate,
                payload.config,
                row.units == "mV",
                prior.quality.config,
                prior.data_validity or unknown_validity(prior.summary.samples),
            )
        analysis.import_configuration = prior.import_configuration
        analysis.summary.duration = prior.summary.duration
        analysis.qualified.summary.duration = prior.summary.duration
        analysis.qualified.coverage.requested_duration = prior.summary.duration
        analysis.warnings = [
            w for w in prior.warnings if w.startswith(("Source amplitude", "Manual rate", "Timestamp jitter"))
        ] + analysis.warnings
        save_analysis(row, analysis, arrays)
        return recording(row)


@app.get("/api/ecg/{record_id}", response_model=Recording)
def get_record(record_id: str, request: Request):
    with database() as db:
        return recording(owned(db, record_id, request.state.owner))


@app.get("/api/ecg/{record_id}/summary", response_model=Summary)
def summary(record_id: str, request: Request, qualified: bool = False):
    with database() as db:
        analysis = read_analysis(owned(db, record_id, request.state.owner))
        return analysis.qualified.summary if qualified else analysis.summary


@app.get("/api/ecg/{record_id}/measurements", response_model=QualifiedMeasurements)
def measurements(record_id: str, request: Request):
    with database() as db:
        return read_analysis(owned(db, record_id, request.state.owner)).qualified


@app.get("/api/ecg/{record_id}/delineation")
def waveform_delineation(
    record_id: str,
    request: Request,
    start: float = Query(0, ge=0),
    end: float | None = Query(None, gt=0),
):
    """Experimental P/QRS/T landmarks for one viewport or selected region."""
    with database() as db:
        row = owned(db, record_id, request.state.owner)
        analysis, arrays = read_analysis(row), read_arrays(row)
        region_end = analysis.summary.duration if end is None else end
        if (
            start >= region_end
            or start > analysis.summary.duration
            or region_end > analysis.summary.duration + 1e-6
        ):
            raise HTTPException(status_code=422, detail="Delineation region must lie within this recording.")
        return delineate_region(
            record_id, analysis, arrays, start, region_end, method="dwt_cwt_onset"
        )


@app.get("/api/ecg/{record_id}/signal", response_model=SignalPayload)
def signal_view(
    record_id: str,
    request: Request,
    start: float = Query(0, ge=0),
    end: float | None = None,
    max_points: int = Query(3000, ge=100, le=20000),
):
    with database() as db:
        row = owned(db, record_id, request.state.owner)
        analysis, arrays = read_analysis(row), read_arrays(row)
        fs, duration = analysis.summary.sampling_rate, analysis.summary.duration
        end = duration if end is None else end
        if not np.isfinite(end) or end <= start or start > duration or end > duration + 1e-6:
            raise ValueError("Viewport must lie within this recording.")
        lo, hi = int(np.floor(start * fs)), min(len(arrays["raw"]), int(np.ceil(end * fs)) + 1)
        indices = np.arange(lo, hi)
        if len(indices) > max_points:
            # Preserve raw and filtered extrema in each time bin, plus endpoints.
            bins = np.array_split(indices, max(1, (max_points - 2) // 4))
            selected = [lo, hi - 1]
            for group in bins:
                for stage in ("prepared", "filtered"):
                    values = arrays[stage][group]
                    selected += [int(group[np.argmin(values)]), int(group[np.argmax(values)])]
            indices = np.unique(selected)
        # Keep excluded-span boundaries visible even when display decimation is
        # active; otherwise a line renderer could visually reconnect the gap.
        if analysis.data_validity:
            edges = [
                i
                for v in analysis.data_validity.intervals
                if v.state != "observed"
                for i in (max(lo, v.start), min(hi, v.end) - 1)
                if lo <= i < hi
            ]
            indices = np.unique(np.r_[indices, edges]).astype(int)
        raw = arrays["raw"][indices]
        return SignalPayload(
            **{
                "qualified_" + key: [
                    float(x) if np.isfinite(x) else None
                    for x in arrays.get("qualified_" + key, np.full(len(arrays["raw"]), np.nan))[indices]
                ]
                for key in ("filtered", "baseline", "bandpass")
            },
            data_coverage=coverage(
                analysis.data_validity or unknown_validity(len(arrays["raw"])),
                fs,
                int(np.ceil(start * fs)),
                min(len(arrays["raw"]), int(np.floor(end * fs)) + 1),
                end - start,
            ),
            times=(indices / fs).tolist(),
            sample_indices=indices.tolist(),
            raw=[float(x) if np.isfinite(x) else None for x in raw],
            filtered=arrays["filtered"][indices].tolist(),
            baseline=arrays["baseline"][indices].tolist(),
            bandpass=arrays["bandpass"][indices].tolist(),
            original_samples=hi - lo,
            displayed_samples=len(indices),
            revision=analysis.revision,
        )


@app.get("/api/ecg/{record_id}/beats", response_model=list[Beat])
def beats(record_id: str, request: Request, qualified: bool = False):
    with database() as db:
        analysis = read_analysis(owned(db, record_id, request.state.owner))
        return analysis.qualified.beats if qualified else analysis.beats


@app.get("/api/ecg/{record_id}/beats/{index}")
def beat_window(record_id: str, index: int, request: Request, qualified: bool = False) -> dict:
    with database() as db:
        row = owned(db, record_id, request.state.owner)
        analysis, arrays = read_analysis(row), read_arrays(row)
        selected_beats = analysis.qualified.beats if qualified else analysis.beats
        if not 1 <= index <= len(selected_beats):
            raise HTTPException(404, "Beat not found.")
        beat = selected_beats[index - 1]
        fs = analysis.summary.sampling_rate
        lo, hi = (
            max(0, beat.sample - round(fs * 0.25)),
            min(len(arrays["raw"]), beat.sample + round(fs * 0.45) + 1),
        )
        template_key, filtered_key = "template", "filtered"
        if qualified:
            span = next(s for s in analysis.qualified.spans if s.id == beat.span_id)
            lo, hi = max(lo, span.start), min(hi, span.end)
            template_key, filtered_key = f"qualified_template_{span.start}", "qualified_filtered"
        return {
            "beat": beat.model_dump(),
            "time": ((np.arange(lo, hi) - beat.sample) / fs * 1000).tolist(),
            "signal": arrays[filtered_key][lo:hi].tolist(),
            "template": arrays.get(template_key, np.array([])).tolist(),
            "template_time": (arrays["beat_time"] * 1000).tolist(),
        }


@app.get("/api/ecg/{record_id}/morphology")
def morphology(record_id: str, request: Request, qualified: bool = False) -> dict:
    with database() as db:
        row = owned(db, record_id, request.state.owner)
        analysis, arrays = read_analysis(row), read_arrays(row)
        if qualified and (
            len(analysis.qualified.spans) != 1 or analysis.qualified.spans[0].status != "complete"
        ):
            return {
                "time": [],
                "template": [],
                "windows": [],
                "measurement_status": analysis.qualified.measurement_status["mean_similarity"].model_dump(),
                "display_note": "Combined morphology unavailable: disjoint segments or unknown/insufficient observed data. Individual beat templates use their own span.",
            }
        if qualified:
            span = analysis.qualified.spans[0]
            arrays = {
                **arrays,
                "filtered": arrays["qualified_filtered"],
                "template": arrays[f"qualified_template_{span.start}"],
            }
        fs, windows = analysis.summary.sampling_rate, []
        for beat in (analysis.qualified.beats if qualified else analysis.beats)[:60]:
            lo, hi = beat.sample - round(fs * 0.25), beat.sample + round(fs * 0.45) + 1
            if lo >= (span.start if qualified else 0) and hi <= (
                span.end if qualified else len(arrays["filtered"])
            ):
                windows.append(arrays["filtered"][lo:hi].tolist())
        return {
            "time": (arrays["beat_time"] * 1000).tolist(),
            "template": arrays["template"].tolist(),
            "windows": windows,
            "display_note": "At most 60 individual beats displayed; the mean template uses all complete beats.",
        }


@app.get("/api/ecg/{record_id}/frequency")
def frequency(record_id: str, request: Request, qualified: bool = False) -> dict:
    with database() as db:
        row = owned(db, record_id, request.state.owner)
        arrays = read_arrays(row)
        if qualified and read_analysis(row).qualified.coverage.analysis_eligible_fraction != 1:
            return {
                "frequency": [],
                "power": [],
                "raw_power": [],
                "measurement_status": {"status": "unavailable", "reasons": ["continuous_record_required"]},
            }
        return {
            "frequency": arrays["psd_frequency"].tolist(),
            "power": arrays["psd_power"].tolist(),
            "raw_power": arrays["psd_raw_power"].tolist(),
        }


@app.get("/api/ecg/{record_id}/events", response_model=list[Event])
def events(record_id: str, request: Request, qualified: bool = False):
    with database() as db:
        analysis = read_analysis(owned(db, record_id, request.state.owner))
        return analysis.qualified.events if qualified else analysis.events


@app.post("/api/ecg/{record_id}/segment/analyze", response_model=Segment)
def segment(record_id: str, payload: Region, request: Request):
    with database() as db:
        row = owned(db, record_id, request.state.owner)
        result = analyze_segment(read_analysis(row), read_arrays(row), payload, row.units)
        row.regions = {**row.regions, "selected": payload.model_dump()}
        return result


@app.post("/api/ecg/{record_id}/compare")
def compare(record_id: str, payload: CompareRequest, request: Request) -> dict:
    with database() as db:
        row = owned(db, record_id, request.state.owner)
        analysis, arrays = read_analysis(row), read_arrays(row)
        a, b = [analyze_segment(analysis, arrays, region, row.units) for region in (payload.a, payload.b)]
        row.regions = {**row.regions, "a": payload.a.model_dump(), "b": payload.b.model_dump()}
        return {"a": a.model_dump(), "b": b.model_dump()}


@app.delete("/api/ecg/{record_id}/selection")
def clear_selection(record_id: str, request: Request) -> dict:
    with database() as db:
        row = owned(db, record_id, request.state.owner)
        row.regions = {key: value for key, value in row.regions.items() if key != "selected"}
    return {"ok": True}


@app.post("/api/ecg/{record_id}/regions")
def save_region(record_id: str, payload: SavedRegion, request: Request) -> dict:
    with database() as db:
        row = owned(db, record_id, request.state.owner)
        if payload.end > row.summary["duration"] or payload.end - payload.start < 0.1:
            raise ValueError("Choose at least 100 ms within this recording.")
        row.regions = {**row.regions, payload.slot: {"start": payload.start, "end": payload.end}}
        return row.regions


@app.post("/api/ecg/{record_id}/annotations")
def annotate(record_id: str, payload: Annotation, request: Request) -> dict:
    with database() as db:
        row = owned(db, record_id, request.state.owner)
        if payload.end > row.summary["duration"]:
            raise ValueError("Annotation must lie within the recording.")
        annotation = {"id": str(uuid4()), **payload.model_dump(), "created_at": utcnow()}
        row.annotations = [*row.annotations, annotation]
        return annotation


@app.delete("/api/ecg/{record_id}/annotations/{annotation_id}")
def remove_annotation(record_id: str, annotation_id: str, request: Request) -> dict:
    with database() as db:
        row = owned(db, record_id, request.state.owner)
        row.annotations = [a for a in row.annotations if a["id"] != annotation_id]
    return {"ok": True}


@app.get("/api/ecg/{record_id}/conversation")
def conversation(record_id: str, request: Request) -> list[dict]:
    with database() as db:
        return owned(db, record_id, request.state.owner).conversation


@app.post("/api/ecg/{record_id}/assistant", response_model=AssistantResponse)
async def assistant(record_id: str, payload: AssistantRequest, request: Request):
    greeting = re.fullmatch(
        r"(?:hi|hello|hey|good (?:morning|afternoon|evening))(?:\s+there)?[\s.!?]*",
        payload.message.strip(),
        re.IGNORECASE,
    ) is not None
    urgent = re.search(
        r"severe chest pain|fainting|severe shortness of breath|can't breathe|cannot breathe",
        payload.message,
        re.IGNORECASE,
    )
    with database() as db:
        row = owned(db, record_id, request.state.owner)
        revision = row.revision
        context = None
        if not greeting and not urgent:
            try:
                context = build_context(row, payload)
            except ContextBudgetExceeded:
                return AssistantResponse(
                    provider="unavailable",
                    context=None,
                    answer="Assistant context unavailable: selected evidence cannot fit safely. Select a smaller region.",
                    limitations=[
                        "The 30,000-character context limit was exceeded. No provider request was made."
                    ],
                )
        history = [
            turn
            for turn in row.conversation
            if turn.get("references", {}).get("revision") == revision
            and turn.get("references", {}).get("measurement_schema_version") == 2
            and turn.get("response", {}).get("provider") not in ("greeting", "safety", "error", "none")
        ]
    # Urgent symptom guidance is available even without an AI provider.
    if greeting:
        result = AssistantResponse(
            answer="Hi! What would you like to know about your ECG?",
            provider="greeting",
            answer_kind="conversation",
        )
    elif urgent:
        result = AssistantResponse(
            answer="If you are experiencing severe chest pain, fainting, or severe difficulty breathing, seek urgent medical help now or call your local emergency number. Do not wait for ECG Insight to analyze this recording.",
            provider="safety",
            context=context,
        )
        selected_adapter = "SafetyResponse"
    else:
        selected_provider = provider(payload.demo_mode)
        selected_adapter = type(selected_provider).__name__
        try:
            result = await selected_provider.answer(payload.message, context, history)
        except (httpx.HTTPError, TimeoutError, ValueError, KeyError, IndexError, TypeError) as exc:
            # Never expose provider credentials, upstream response bodies, or internal endpoints.
            status = exc.response.status_code if isinstance(exc, httpx.HTTPStatusError) else None
            category = (
                "http_status" if isinstance(exc, httpx.HTTPStatusError)
                else "timeout" if isinstance(exc, (httpx.TimeoutException, TimeoutError))
                else "network" if isinstance(exc, httpx.HTTPError)
                else "invalid_response"
            )
            logging.getLogger(__name__).warning(
                "AI provider request failed: category=%s status=%s", category, status
            )
            if status == 429:
                message = "The AI service is limiting requests right now. Try again later."
            elif category == "timeout":
                message = "The AI service took too long to respond. Try asking again."
            elif category == "invalid_response":
                message = "The AI service returned an incomplete or unreadable reply. Try asking again."
            else:
                message = "The AI service could not answer right now. Try again or use the demo explainer."
            result = AssistantResponse(
                answer=message,
                provider="error",
                limitations=["External AI response unavailable."],
                context=context,
            )
    created_at = utcnow()
    if context is not None:
        result.evidence_provenance = assistant_evidence_provenance(context, result, selected_adapter, created_at)
    with database() as db:
        row = owned(db, record_id, request.state.owner)
        if row.revision != revision:
            raise HTTPException(
                409,
                "Recording configuration changed while the assistant was responding. Ask again using the current analysis.",
            )
        refs = {
            "measurement_schema_version": 2,
            "recording_id": record_id,
            "revision": revision,
            "segment": {k: context.selected_segment[k] for k in ("start", "end")}
            if context and context.selected_segment
            else None,
            "beat_index": context.selected_beat.index if context and context.selected_beat else None,
            "event_ids": [e.id for e in context.relevant_events] if context else [],
        }
        row.conversation = [
            *row.conversation,
            {
                "message": payload.message,
                "response": result.model_dump(exclude={"context"}),
                "references": refs,
                "created_at": created_at,
            },
        ][-100:]
    return result


@app.patch("/api/ecg/{record_id}", response_model=HistoryRow)
def rename(record_id: str, payload: RenameRequest, request: Request):
    with database() as db:
        row = owned(db, record_id, request.state.owner)
        if not payload.filename.strip():
            raise ValueError("Enter a recording name.")
        row.filename = payload.filename.strip()
        return compact_history(row)


@app.delete("/api/ecg/{record_id}")
def delete(record_id: str, request: Request) -> dict:
    with database() as db:
        row = owned(db, record_id, request.state.owner)
        folder = record_directory(row.id).resolve()
        root = settings.data_dir.resolve()
        if folder.parent != root:
            raise ValueError("Invalid recording path.")
        db.delete(row)
    if folder.exists():
        shutil.rmtree(folder)
    return {"ok": True}
