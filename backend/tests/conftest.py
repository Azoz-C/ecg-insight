import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine


@pytest.fixture
def client(tmp_path, monkeypatch):
    from app import storage
    from app.config import settings
    from app.main import app

    engine = create_engine(f"sqlite:///{tmp_path / 'test.db'}", connect_args={"check_same_thread": False})
    monkeypatch.setattr(storage, "engine", engine)
    monkeypatch.setattr(settings, "data_dir", tmp_path)
    monkeypatch.setattr(settings, "ai_provider", "none")
    monkeypatch.setattr(settings, "openai_api_key", "")
    with TestClient(app) as test_client:
        yield test_client
    engine.dispose()
