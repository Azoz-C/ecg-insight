from app.ml.model_interface import ECGClassifier

classifier: ECGClassifier | None = None


def classification_status() -> dict:
    return {"status": "Not configured" if classifier is None else "Research / Experimental"}
