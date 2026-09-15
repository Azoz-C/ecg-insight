import hashlib
import json
from contextlib import contextmanager
from datetime import UTC, datetime
from functools import lru_cache
from pathlib import Path
from threading import RLock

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
    read_analysis(row)  # Retire legacy SQI/chat before any endpoint can expose it.
    return row


def save_analysis(row: RecordRow, analysis: Analysis, arrays: dict):
    folder = record_directory(row.id)
    folder.mkdir(exist_ok=True)
    # Versioned files are immutable; committing the DB revision atomically switches readers.
    np.savez_compressed(folder / f"{analysis.revision}.npz", **arrays)
    (folder / f"{analysis.revision}.json").write_text(analysis.model_dump_json(), encoding="utf-8")
    row.revision = analysis.revision
    row.summary = analysis.summary.model_dump()


_quality_migration_lock = RLock()


@lru_cache(maxsize=128)
def _upgrade_quality(record_id, revision, folder_path):
    from app.quality.migration import replace_quality

    folder = Path(folder_path)
    data = json.loads((folder / f"{revision}.json").read_text(encoding="utf-8"))
    from app.models import QualityConfig

    prior_config = data.get("quality", {}).get("config")
    data["quality"] = {}  # Never validate or carry over legacy feature semantics.
    analysis = Analysis.model_validate(data)
    with np.load(folder / f"{revision}.npz", allow_pickle=False) as archive:
        arrays = {key: archive[key] for key in archive.files}
    replace_quality(analysis, arrays["raw"], QualityConfig(**prior_config) if prior_config else None)
    arrays["quality_analysis_signal"] = arrays["raw"].copy()
    np.savez_compressed(folder / f"{analysis.revision}.npz", **arrays)
    (folder / f"{analysis.revision}.json").write_text(analysis.model_dump_json(), encoding="utf-8")
    return analysis.revision


def read_analysis(row: RecordRow) -> Analysis:
    folder = record_directory(row.id)
    data = json.loads((folder / f"{row.revision}.json").read_text(encoding="utf-8"))
    if data.get("quality", {}).get("schema_version") != 3:
        with _quality_migration_lock:
            row.revision = _upgrade_quality(row.id, row.revision, str(folder.resolve()))
        data = json.loads((folder / f"{row.revision}.json").read_text(encoding="utf-8"))
        row.summary = data["summary"]
        row.conversation = []
    return Analysis.model_validate(data)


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
    read_analysis(row)
    return {
        "id": row.id,
        "filename": row.filename,
        "created_at": row.created_at,
        "source": row.source,
        "status": row.status,
        "units": row.units,
        "summary": row.summary,
    }
