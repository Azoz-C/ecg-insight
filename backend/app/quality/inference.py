import hashlib
import json
import logging
from functools import lru_cache
from pathlib import Path

import numpy as np
from scipy.special import expit, softmax

from app.config import settings
from app.quality.model import QualityModelArtifact

# Pinned, data-only research exports; changing a file cannot silently change runtime inference.
RESEARCH_MODELS = {
    "qdb": ("butqdb-sqi-v2-research", "a9d48b84d990ace0f4fb7ffed8ce46d9ab35f657baeba53d22dbbe36e80e4794"),
    "challenge2017": (
        "challenge2017-noise-sqi-v1",
        "9545f4be65d4ed9364c5731b3229f9f38cecb4bceccc4f3436fe09dea056a82a",
    ),
}
RESEARCH_MODEL_DIR = Path(__file__).resolve().parents[2] / "research/models"
logger = logging.getLogger(__name__)


@lru_cache(maxsize=4)
def load_research_model(path, modified_ns, expected_hash):
    payload = Path(path).read_bytes()
    if hashlib.sha256(payload).hexdigest() != expected_hash:
        raise ValueError("Frozen research artifact integrity mismatch.")
    model = json.loads(payload)
    n = len(model["feature_list"])
    if model["feature_version"] != "ecg-sqi-v2.0" or len(set(model["feature_list"])) != n:
        raise ValueError("Incompatible frozen feature schema.")
    if len(model["imputation_medians"]) != n or len(model["means"]) != 2 * n or len(model["scales"]) != 2 * n:
        raise ValueError("Incompatible frozen preprocessing.")
    if not np.isfinite(np.r_[model["imputation_medians"], model["means"], model["scales"]]).all() or np.any(
        np.asarray(model["scales"]) <= 0
    ):
        raise ValueError("Invalid frozen preprocessing values.")
    return model


def research_model_state(name):
    version, digest = RESEARCH_MODELS[name]
    path = RESEARCH_MODEL_DIR / f"{version}.json"
    try:
        return load_research_model(str(path), path.stat().st_mtime_ns, digest)
    except (OSError, ValueError, KeyError, TypeError):
        logger.warning(
            "Research quality model %s is missing, corrupt or incompatible.", version, exc_info=True
        )
        return None


def frozen_probabilities(model, rows):
    """Shared frozen JSON inference, preserving value/indicator order for both exports."""
    values = np.asarray([[row.get(k, np.nan) for k in model["feature_list"]] for row in rows], dtype=float)
    missing = ~np.isfinite(values)
    expanded = np.column_stack(
        [np.where(missing, model["imputation_medians"], values), missing.astype(float)]
    )
    z = (expanded - np.asarray(model["means"])) / np.asarray(model["scales"])
    if model["classes"] == [1, 2, 3]:
        p = softmax(
            (z @ np.asarray(model["coefficients"]).T + model["intercepts"]) / model["temperature"], axis=1
        )
    elif model["classes"] == [0, 1]:
        logits = z @ np.asarray(model["coefficients"]) + model["intercept"]
        p = expit(model["calibration_coefficient"] * logits + model["calibration_intercept"])
    else:
        raise ValueError("Unsupported frozen class order.")
    if not np.isfinite(p).all():
        raise ValueError("Invalid frozen probabilities.")
    return p


@lru_cache(maxsize=4)
def load_model(path, modified_ns):
    return QualityModelArtifact.model_validate_json(Path(path).read_text(encoding="utf-8"))


def model_state():
    path = settings.quality_model_path
    if not path:
        return (
            None,
            "uncalibrated",
            {
                "name": None,
                "version": None,
                "training_dataset": None,
                "validation_metrics": None,
                "calibration_method": None,
                "validation_status": "No model trained or configured for this application.",
            },
        )
    try:
        model = load_model(path, Path(path).stat().st_mtime_ns)
    except (OSError, ValueError):
        return None, "invalid_model", {"validation_status": "Model artifact unavailable or incompatible."}
    metadata = model.metadata
    # A 12-lead record-level label inherited by one lead is not single-lead ground truth.
    if metadata.get("deployment_domain") != "application_single_lead" or not metadata.get(
        "application_validation_report"
    ):
        return None, "domain_not_validated", metadata
    return model, "calibrated_research", metadata


def probability(model, features):
    values = np.array(
        [features[k].value if k in features and features[k].available else np.nan for k in model.feature_list]
    )
    missing = ~np.isfinite(values)
    if missing.all():
        return None
    filled = np.where(missing, model.imputation_medians, values)
    expanded = np.r_[filled, missing.astype(float)]
    z = (expanded - np.asarray(model.means)) / np.asarray(model.scales)
    logit = float(z @ model.coefficients + model.intercept)
    return float(expit(model.calibration_coefficient * logit + model.calibration_intercept))
