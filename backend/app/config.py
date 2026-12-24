from pathlib import Path
from typing import Literal

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=("../.env", ".env"), extra="ignore")
    database_url: str = "sqlite:///./data/ecg.db"
    data_dir: Path = Path("./data")
    max_upload_mb: int = 25
    max_samples: int = 2_000_000
    ai_provider: str = "none"
    openai_api_key: str = ""
    gemini_api_key: str = ""
    ai_base_url: str = "https://api.openai.com/v1"
    ai_model: str = ""
    ai_reasoning_effort: Literal["medium"] = "medium"
    allowed_origins: str = (
        "http://localhost:3000,http://127.0.0.1:3000,http://localhost:5173,http://127.0.0.1:5173"
    )
    cookie_secure: bool = False
    quality_model_path: str | None = None


settings = Settings()
