"""Application configuration loaded from environment / .env file."""
import os
from pathlib import Path

from dotenv import load_dotenv
from pydantic_settings import BaseSettings, SettingsConfigDict

_ENV_FILE = Path(__file__).parent.parent / ".env"
load_dotenv(_ENV_FILE, override=True)


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=str(_ENV_FILE), env_file_encoding="utf-8", extra="ignore")

    # Google Gemini — accepts GOOGLE_API_KEY or GEMINI_API_KEY
    google_api_key: str = ""
    gemini_api_key: str = ""
    gemini_model: str = "gemini-2.5-flash"
    gemini_extraction_model: str = "gemini-2.5-pro"
    gemini_locator_model: str = "gemini-2.5-pro"
    gemini_explain_model: str = "gemini-2.5-flash"

    @property
    def resolved_api_key(self) -> str:
        return (
            self.google_api_key
            or self.gemini_api_key
            or os.environ.get("GEMINI_API_KEY", "")
            or os.environ.get("GOOGLE_API_KEY", "")
        )
    
    # Qdrant Database
    glypad_qdrant_path: str = "./glypad_qdrant_db"

    # File handling
    max_upload_mb: int = 25
    upload_dir: str = "uploads"
    output_dir: str = "outputs"
    enable_result_cache: bool = False
    qc_cache_version: str = "gdtx-v2"

    # MongoDB
    mongodb_uri: str = "mongodb+srv://shreyassai56_db_user:Rwd8ohtOnyFYnuFV@cluster0.tmpohjh.mongodb.net/"
    mongodb_db: str = "glypad_db"

    # QC scoring weights (points deducted per severity)
    weight_critical: int = 20
    weight_major: int = 7
    weight_minor: int = 2

    # Release decision: fail if any critical, or score below threshold
    pass_score_threshold: int = 70
    required_cleanliness_note: bool = False
    required_inspection_note: bool = False


settings = Settings()
