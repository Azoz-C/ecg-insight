import hashlib
import json
from contextlib import contextmanager
from datetime import UTC, datetime
from pathlib import Path

import numpy as np
from sqlalchemy import JSON, String, create_engine, select
from sqlalchemy.orm import DeclarativeBase, Mapped, Session, mapped_column

from app.config import settings
from app.models import Analysis, Recording


class Base(DeclarativeBase):
    pass


class RecordRow(Base):
    __tablename__ = "recordings"
    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    owner: Mapped[str] = mapped_column(String(64), index=True)
    filename: Mapped[str] = mapped_column(String(160))
    created_at: Mapped[str] = mapped_column(String(40))
    units: Mapped[str] = mapped_column(String(20))
    source_units: Mapped[str] = mapped_column(String(20))
    source: Mapped[str] = mapped_column(String(40))
    status: Mapped[str] = mapped_column(String(20), default="ready")
    revision: Mapped[str] = mapped_column(String(36))
    summary: Mapped[dict] = mapped_column(JSON)
    annotations: Mapped[list] = mapped_column(JSON, default=list)
    regions: Mapped[dict] = mapped_column(JSON, default=dict)
    conversation: Mapped[list] = mapped_column(JSON, default=list)


class UploadRow(Base):
    __tablename__ = "uploads"
    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    owner: Mapped[str] = mapped_column(String(64), index=True)
    filename: Mapped[str] = mapped_column(String(160))
    created_at: Mapped[str] = mapped_column(String(40))


settings.data_dir.mkdir(parents=True, exist_ok=True)
engine = create_engine(
    settings.database_url,
    connect_args={"check_same_thread": False} if settings.database_url.startswith("sqlite") else {},
)


def initialize():
    Base.metadata.create_all(engine)


@contextmanager
def database():
    with Session(engine) as session:
        yield session
        session.commit()


def utcnow() -> str:
    return datetime.now(UTC).isoformat()


def owner_hash(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def record_directory(record_id: str) -> Path:
    # Even internal callers must use a canonical UUID before filesystem access.
    from uuid import UUID

    safe = str(UUID(record_id))
    return settings.data_dir / safe


def owned(session: Session, record_id: str, owner: str) -> RecordRow:
    from fastapi import HTTPException

    row = session.scalar(select(RecordRow).where(RecordRow.id == record_id, RecordRow.owner == owner))
    if row is None:
        raise HTTPException(404, "Recording not found in this browser session.")
    return row


def save_analysis(row: RecordRow, analysis: Analysis, arrays: dict):
    folder = record_directory(row.id)
    folder.mkdir(exist_ok=True)
    # Versioned files are immutable; committing the DB revision atomically switches readers.
    np.savez_compressed(folder / f"{analysis.revision}.npz", **arrays)
    (folder / f"{analysis.revision}.json").write_text(analysis.model_dump_json(), encoding="utf-8")
    row.revision = analysis.revision
    row.summary = analysis.summary.model_dump()


def read_analysis(row: RecordRow) -> Analysis:
    folder = record_directory(row.id)
    data = json.loads((folder / f"{row.revision}.json").read_text(encoding="utf-8"))
    if data.get("quality", {}).get("schema_version") != 4:
        # Presentation only: never rewrite archived bytes, revisions, or conversations.
        from app.models import Quality
        from app.quality.common import feature
        from app.quality.features import FEATURE_NAMES

        old = data.get("quality", {})
        historical = Quality(
            historical_schema_version=old.get("schema_version", 1),
            provenance_status="historical_not_reassessed",
            assessment_status="historical_not_reassessed",
            assessment_reasons=["Explicit reanalysis required for current validity checks."],
            label="Historical analysis — not reassessed; review required.",
            combined_review_status="requires_review",
            review_status="requires_review",
            classification="requires_review",
            features={k: feature(None, "Historical result not reassessed") for k in FEATURE_NAMES},
            model_metadata={
                "historical_model_metadata": old.get("model_metadata", {}),
                "historical_revision": row.revision,
            },
            config=old.get("config", {}),
        )
        data["quality"] = historical.model_dump()
        data["summary"]["quality_score"] = None
        data["summary"]["quality_label"] = historical.label
        data["warnings"] = [*data.get("warnings", []), historical.label]
    analysis = Analysis.model_validate(data)
    if analysis.qualified is None:
        from app.processing.qualified import legacy_qualified

        analysis.qualified = legacy_qualified(analysis)
    return analysis


def read_arrays(row: RecordRow) -> dict:
    with np.load(record_directory(row.id) / f"{row.revision}.npz", allow_pickle=False) as data:
        return {key: data[key] for key in data.files}


def recording(row: RecordRow) -> Recording:
    analysis = read_analysis(row)
    return Recording(
        import_configuration=analysis.import_configuration,
        id=row.id,
        filename=row.filename,
        created_at=row.created_at,
        units=row.units,
        source_units=row.source_units,
        source=row.source,
        status=row.status,
        analysis=analysis,
        annotations=row.annotations,
        regions=row.regions,
    )


def compact_history(row: RecordRow) -> dict:
    analysis = read_analysis(row)
    return {
        "id": row.id,
        "filename": row.filename,
        "created_at": row.created_at,
        "source": row.source,
        "status": row.status,
        "units": row.units,
        "summary": analysis.summary.model_dump(),
        "qualified_summary": analysis.qualified.summary.model_dump(),
        "data_coverage": analysis.qualified.coverage.model_dump(),
        "measurement_status": {k: v.model_dump() for k, v in analysis.qualified.measurement_status.items()},
    }
