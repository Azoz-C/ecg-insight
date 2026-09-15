from typing import Protocol

import numpy as np
from pydantic import BaseModel, Field


class ClassifierResult(BaseModel):
    label: str
    confidence: float = Field(ge=0, le=1)
    probabilities: dict[str, float]
    model_name: str
    model_version: str
    status: str = "Research / Experimental"


class ECGClassifier(Protocol):
    def predict_recording(self, samples: np.ndarray, sampling_rate: float) -> ClassifierResult: ...
    def predict_segment(self, samples: np.ndarray, sampling_rate: float) -> ClassifierResult: ...
    def predict_beat(self, samples: np.ndarray, sampling_rate: float) -> ClassifierResult: ...
