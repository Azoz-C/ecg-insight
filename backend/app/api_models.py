from typing import Any

from pydantic import Field

from app.models import DataCoverage, MeasurementStatus, Model, Summary


class Health(Model):
    status: str
    ai_provider: str
    ai_configured: bool
    max_upload_mb: int


class ColumnInspection(Model):
    name: str
    numeric: bool
    numeric_samples: int
    missing_values: int
    nonnumeric_values: int
    minimum: float | None
    maximum: float | None
    monotonic: bool
    duplicate_timestamps: int
    median_interval: float | None
    irregularity: float | None
    timestamp_span: float | None
    suggested_time_unit: str | None
    time_candidate: bool
    warnings: list[str]
    preview_indices: list[int]
    preview_values: list[float | None]


class UploadInspection(Model):
    upload_id: str
    filename: str
    rows: int
    columns: list[str]
    numeric_columns: list[str]
    suggested_time_column: str | None
    suggested_signal_column: str | None = None
    suggested_time_unit: str | None = None
    estimated_sampling_rate: float | None
    preview: list[dict[str, Any]]
    column_details: list[ColumnInspection]


class SignalPayload(Model):
    qualified_filtered: list[float | None] = Field(default_factory=list)
    qualified_baseline: list[float | None] = Field(default_factory=list)
    qualified_bandpass: list[float | None] = Field(default_factory=list)
    data_coverage: DataCoverage | None = None
    times: list[float]
    raw: list[float | None]
    filtered: list[float]
    baseline: list[float]
    bandpass: list[float]
    sample_indices: list[int]
    original_samples: int
    displayed_samples: int
    revision: str


class HistoryRow(Model):
    qualified_summary: Summary | None = None
    data_coverage: DataCoverage | None = None
    measurement_status: dict[str, MeasurementStatus] = Field(default_factory=dict)
    id: str
    filename: str
    created_at: str
    source: str
    status: str
    units: str
    summary: Summary
