from __future__ import annotations

import base64
import os
from functools import lru_cache
from pathlib import Path
from typing import List

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


ROOT_DIR = Path(__file__).resolve().parents[3]
SERVER_DIR = Path(__file__).resolve().parents[2]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=(str(ROOT_DIR / ".env"), str(SERVER_DIR / ".env")),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_name: str = Field(default="ECHO", alias="ECHO_APP_NAME")
    env: str = Field(default="development", alias="ECHO_ENV")
    debug: bool = Field(default=False, alias="ECHO_DEBUG")
    cors_origins_raw: str = Field(
        default="http://localhost:5173,http://127.0.0.1:5173",
        alias="ECHO_CORS_ORIGINS",
    )

    database_url: str = Field(
        default=f"sqlite:///{(SERVER_DIR / 'echo_local.db').as_posix()}",
        alias="DATABASE_URL",
    )

    jwt_secret: str = Field(
        default="echo-dev-only-jwt-secret-change-in-production-32bytes",
        alias="ECHO_JWT_SECRET",
    )
    jwt_algorithm: str = Field(default="HS256", alias="ECHO_JWT_ALGORITHM")
    access_token_expire_minutes: int = Field(
        default=720, alias="ECHO_ACCESS_TOKEN_EXPIRE_MINUTES"
    )

    encryption_key_raw: str = Field(
        default="MDEyMzQ1Njc4OWFiY2RlZjAxMjM0NTY3ODlhYmNkZWY=",
        alias="ECHO_ENCRYPTION_KEY",
    )

    storage_dir_raw: str = Field(
        default=str(SERVER_DIR / "storage"),
        alias="ECHO_STORAGE_DIR",
    )
    max_upload_size_mb: int = Field(default=25, alias="ECHO_MAX_UPLOAD_SIZE_MB")

    tessdata_prefix: str = Field(default="", alias="TESSDATA_PREFIX")

    llm_api_key: str = Field(default="", alias="ECHO_LLM_API_KEY")
    llm_base_url: str = Field(
        default="https://api.openai.com/v1", alias="ECHO_LLM_BASE_URL"
    )
    llm_model: str = Field(default="gpt-4o-mini", alias="ECHO_LLM_MODEL")

    @property
    def effective_database_url(self) -> str:
        url = self.database_url
        if url.startswith("sqlite") and (self.env == "production" or os.getenv("VERCEL")):
            for env_name in ("POSTGRES_URL", "NEON_DATABASE_URL", "STORAGE_POSTGRES_URL"):
                candidate = os.getenv(env_name, "").strip()
                if candidate:
                    url = candidate
                    break
        if url.startswith("postgres://"):
            url = url.replace("postgres://", "postgresql+psycopg://", 1)
        elif url.startswith("postgresql://") and "+psycopg" not in url:
            url = url.replace("postgresql://", "postgresql+psycopg://", 1)
        return url

    @property
    def cors_origins(self) -> List[str]:
        return [o.strip() for o in self.cors_origins_raw.split(",") if o.strip()]

    @property
    def storage_dir(self) -> Path:
        p = Path(self.storage_dir_raw)
        if not p.is_absolute():
            p = (ROOT_DIR / p).resolve()
        return p

    @property
    def vault_dir(self) -> Path:
        return self.storage_dir / "vault"

    @property
    def reports_dir(self) -> Path:
        return self.storage_dir / "reports"

    @property
    def tmp_dir(self) -> Path:
        return self.storage_dir / "tmp"

    @property
    def max_upload_bytes(self) -> int:
        return self.max_upload_size_mb * 1024 * 1024

    @property
    def aes_key(self) -> bytes:
        raw = self.encryption_key_raw.strip()
        try:
            decoded = base64.urlsafe_b64decode(raw + "=" * (-len(raw) % 4))
            if len(decoded) == 32:
                return decoded
        except Exception:
            pass
        try:
            decoded_hex = bytes.fromhex(raw)
            if len(decoded_hex) == 32:
                return decoded_hex
        except Exception:
            pass
        # Deterministic 32-byte fallback from configured secret string
        import hashlib

        return hashlib.sha256(raw.encode("utf-8")).digest()

    @property
    def local_tessdata_dir(self) -> str | None:
        if self.tessdata_prefix and Path(self.tessdata_prefix).exists():
            return self.tessdata_prefix
        local_td = SERVER_DIR / "tessdata"
        if (local_td / "eng.traineddata").exists():
            return str(local_td)
        return None


@lru_cache
def get_settings() -> Settings:
    settings = Settings()
    for d in (settings.storage_dir, settings.vault_dir, settings.reports_dir, settings.tmp_dir):
        try:
            os.makedirs(d, exist_ok=True)
        except OSError:
            # Read-only filesystem fallback (e.g. serverless container)
            settings.storage_dir_raw = "/tmp/echo_storage"
            for td in (settings.storage_dir, settings.vault_dir, settings.reports_dir, settings.tmp_dir):
                os.makedirs(td, exist_ok=True)
            break
    return settings
