"""Data-only artifact schema; offline training exports JSON, runtime never unpickles or trains."""

from typing import Any

from pydantic import BaseModel, ConfigDict, model_validator

from app.quality.common import FEATURE_VERSION


class QualityModelArtifact(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)
    feature_version: str = FEATURE_VERSION
    feature_list: list[str]
    imputation_medians: list[float]
    means: list[float]
    scales: list[float]
    coefficients: list[float]
    intercept: float
    calibration_coefficient: float
    calibration_intercept: float
    metadata: dict[str, Any]

    @model_validator(mode="after")
    def dimensions(self):
        n = len(self.feature_list)
        if not n or len(set(self.feature_list)) != n or len(self.imputation_medians) != n:
            raise ValueError("Invalid feature schema.")
        if any(len(v) != 2 * n for v in (self.means, self.scales, self.coefficients)) or any(
            s <= 0 for s in self.scales
        ):
            raise ValueError("Expected value plus missingness-indicator features and positive scales.")
        if self.feature_version != FEATURE_VERSION:
            raise ValueError("Feature engine version does not match the model.")
        if self.metadata.get("calibration_method") != "sigmoid":
            raise ValueError("This runtime supports exported sigmoid calibration only.")
        return self
