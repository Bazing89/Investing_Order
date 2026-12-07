from functools import lru_cache
from pathlib import Path

from pydantic import SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict

ROOT = Path(__file__).resolve().parent


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=ROOT / ".env", env_file_encoding="utf-8", extra="ignore"
    )

    database_url: str

    embed_model: str
    embed_dim: int
    embed_api_key: SecretStr

    data_dir: Path = ROOT.parent / "sample-data" / "synthetic"
    exclude_patterns: list[str] = [
        "06_Evaluation/*",
        "07_Metadata/*",
        "*/CANON_reference.md",
    ]

    top_k: int = 5

    # transcript parents- longest window
    transcript_window_words: int = 800
    chunk_words: int = 250

    # free-tier throttling
    requests_per_minute: float = 10
    tokens_per_minute: int = 25000
    embed_batch_size: int = 20


@lru_cache
def get_settings() -> Settings:
    return Settings()
