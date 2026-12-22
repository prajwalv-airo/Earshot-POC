"""Settings from environment variables (see .env.example)."""

from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

REPO_ROOT = Path(__file__).resolve().parents[3]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    data_dir: Path = REPO_ROOT / "data" / "mock-data"
    replay_dir: Path = REPO_ROOT / "data" / "replay"
    database_url: str = "postgresql://poc:poc@localhost:5441/poc"

    # live: Azure OpenAI (app and demo). record: live, saving replies to replay_dir.
    # replay: saved replies only, no model calls (tests and CI). See app/core/replay.py.
    llm_mode: str = "live"
    llm_timeout_seconds: float = 120  # one hung call must not stall a batch
    llm_max_retries: int = 4
    azure_openai_endpoint: str = ""  # the plain resource address, without /openai/v1
    azure_openai_api_key: str = ""
    azure_openai_api_version: str = "2024-10-21"
    azure_openai_deployment: str = ""


settings = Settings()
