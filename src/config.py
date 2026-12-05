import os
from dataclasses import dataclass, field
from pathlib import Path

from dotenv import load_dotenv


BASE_DIR = Path(__file__).resolve().parent.parent

load_dotenv(BASE_DIR / ".env")


@dataclass(frozen=True)
class Settings:
    app_name: str = "ClearDesk AI"
    app_version: str = "0.1.0"

    app_env: str = os.getenv(
        "APP_ENV", "development"
    )

    gemini_api_key: str = field(
    default=os.getenv("GEMINI_API_KEY", ""),
    repr=False
    
    )

    gemini_model: str = os.getenv(
        "GEMINI_MODEL", "gemini-3.5-flash"
    )

    database_path: Path = BASE_DIR / os.getenv(
        "DATABASE_PATH", "data/cleardesk.db"
    )

    policies_dir: Path = (
        BASE_DIR / "data" / "synthetic_policies"
    )

    requests_dir: Path = (
        BASE_DIR / "data" / "synthetic_requests"
    )

    max_upload_size_mb: int = 10
    max_document_chars: int = 30000

    def validate_ai_config(self) -> None:
        if not self.gemini_api_key.strip():
            raise RuntimeError(
                "GEMINI_API_KEY is missing. "
                "Configure it in your .env file."
            )

        if not self.gemini_model.strip():
            raise RuntimeError(
                "GEMINI_MODEL is missing."
            )


settings = Settings()