from functools import lru_cache
from pathlib import Path

from pydantic import AliasChoices, Field, SecretStr, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")
    environment: str = "development"
    database_url: str = "mysql+pymysql://proposal@127.0.0.1:3306/proposal"
    db_pool_size: int = Field(5, ge=1, le=20)
    db_max_overflow: int = Field(2, ge=0, le=10)
    db_pool_recycle: int = 1800
    jwt_secret: SecretStr = SecretStr("development-only-change-this-32-character-secret")
    access_token_minutes: int = Field(30, ge=1, le=120)
    auth_hash_concurrency: int = Field(2, ge=1, le=4)
    cookie_secure: bool = False
    allowed_origins: str = "http://localhost:8000,http://127.0.0.1:8000,http://localhost:5173"
    bootstrap_email: str = "admin@example.org"
    bootstrap_password: SecretStr | None = None
    google_client_id: str = ""
    google_client_secret: SecretStr | None = None
    google_redirect_uri: str = Field(
        default="",
        validation_alias=AliasChoices(
            "GOOGLE_REDIRECT_URI", "GOOGLE_CALLBACK_URL", "GOOGLE_REDIRECT_URL", "GOOGLE_CALLBACK"
        ),
    )
    google_workspace_domain: str = ""
    hrmis_api_url: str = ""
    hrmis_api_url1: str = ""
    hrmis_api_url2: str = ""
    hrmis_api_token: SecretStr | None = None
    storage_root: Path = Path("storage")
    static_dir: Path = Path(__file__).resolve().parents[3] / "frontend/dist"
    max_upload_mb: int = Field(25, ge=1, le=100)
    max_extracted_chars: int = 500_000
    max_archive_mb: int = 100
    job_workers: int = Field(1, ge=0, le=4)
    job_lease_seconds: int = Field(60, ge=6)
    job_poll_seconds: float = 1
    ai_provider: str = "disabled"
    enable_stub_provider: bool = False
    ai_timeout_s: int = Field(90, ge=1, le=600)
    ai_validation_retries: int = Field(2, ge=0, le=5)
    ai_chunk_chars: int = Field(6000, ge=500, le=12000)
    ollama_base_url: str = ""
    ollama_model: str = "llama3.2"
    ollama_context_size: int = Field(4096, ge=2048, le=32768)
    ollama_max_output_tokens: int = Field(1024, ge=256, le=8192)
    ollama_threads: int = Field(2, ge=1, le=16)
    external_base_url: str = ""
    external_model: str = ""
    external_api_key: SecretStr | None = None
    pdf_enabled: bool = False
    soffice_path: str = "soffice"
    pdf_timeout_s: int = Field(90, ge=1, le=600)

    @model_validator(mode="after")
    def secure_config(self) -> "Settings":
        if not self.database_url.startswith("mysql+pymysql://"):
            raise ValueError("Only MySQL using PyMySQL is supported, including tests")
        if self.environment == "production":
            secret = self.jwt_secret.get_secret_value()
            if len(secret) < 32 or secret.startswith("development"):
                raise ValueError("Set a unique JWT_SECRET of at least 32 characters")
        return self


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
