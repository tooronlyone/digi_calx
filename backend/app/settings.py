import json
import secrets
from functools import lru_cache
from pathlib import Path
from typing import Literal, Optional
from urllib.parse import urlparse

from pydantic import EmailStr, Field, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


Environment = Literal["development", "test", "production"]
JwtAlgorithm = Literal["HS256", "HS384", "HS512"]
BASE_DIR = Path(__file__).resolve().parent.parent
DEVELOPMENT_DATABASE_URL = f"sqlite:///{(BASE_DIR / 'digi_calx.db').as_posix()}"
DEVELOPMENT_CORS_ORIGINS = "http://localhost:5173,http://127.0.0.1:5173"


def _looks_like_placeholder(value: str) -> bool:
    normalized = value.lower().replace("_", "-")
    markers = (
        "change-me",
        "changeme",
        "placeholder",
        "replace-me",
        "replace-this",
        "your-secret",
        "example-secret",
        "default-secret",
        "dev-secret",
    )
    return any(marker in normalized for marker in markers)


def _parse_origins(raw: str) -> tuple[str, ...]:
    value = raw.strip()
    if not value:
        return ()
    if value.startswith("["):
        try:
            parsed = json.loads(value)
        except json.JSONDecodeError as exc:
            raise ValueError("DIGICALX_CORS_ORIGINS must be CSV or a JSON string array") from exc
        if not isinstance(parsed, list) or not all(isinstance(item, str) for item in parsed):
            raise ValueError("DIGICALX_CORS_ORIGINS JSON value must be a string array")
        candidates = parsed
    else:
        candidates = value.split(",")

    origins: list[str] = []
    for candidate in candidates:
        origin = candidate.strip().rstrip("/")
        if not origin:
            continue
        if origin == "*":
            origins.append(origin)
            continue
        parsed_origin = urlparse(origin)
        if (
            parsed_origin.scheme not in ("http", "https")
            or not parsed_origin.netloc
            or parsed_origin.path not in ("", "/")
            or parsed_origin.params
            or parsed_origin.query
            or parsed_origin.fragment
            or parsed_origin.username
            or parsed_origin.password
        ):
            raise ValueError(f"Invalid CORS origin: {origin!r}")
        origins.append(origin)
    return tuple(dict.fromkeys(origins))


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_prefix="DIGICALX_",
        env_file=BASE_DIR / ".env",
        env_file_encoding="utf-8",
        extra="ignore",
        hide_input_in_errors=True,
    )

    environment: Environment = "development"
    jwt_secret: Optional[str] = Field(default=None, repr=False)
    jwt_algorithm: JwtAlgorithm = "HS256"
    access_token_expire_minutes: Optional[int] = None
    database_url: Optional[str] = None
    cors_origins: Optional[str] = None
    admin_bootstrap_enabled: bool = False
    admin_bootstrap_email: Optional[EmailStr] = None
    admin_bootstrap_password: Optional[str] = Field(default=None, repr=False)

    @model_validator(mode="after")
    def validate_security_configuration(self) -> "Settings":
        if self.access_token_expire_minutes is None:
            if self.environment == "development":
                self.access_token_expire_minutes = 60 * 24 * 7
            else:
                raise ValueError(
                    f"DIGICALX_ACCESS_TOKEN_EXPIRE_MINUTES is required in {self.environment}"
                )
        if self.access_token_expire_minutes <= 0:
            raise ValueError("DIGICALX_ACCESS_TOKEN_EXPIRE_MINUTES must be positive")

        if not self.jwt_secret:
            if self.environment == "development":
                # Process-local only: restarting invalidates existing development tokens.
                self.jwt_secret = secrets.token_urlsafe(48)
            else:
                raise ValueError(f"DIGICALX_JWT_SECRET is required in {self.environment}")
        if self.environment == "production":
            if len(self.jwt_secret) < 32 or _looks_like_placeholder(self.jwt_secret):
                raise ValueError("DIGICALX_JWT_SECRET must be strong and non-placeholder in production")

        if not self.database_url:
            if self.environment == "development":
                self.database_url = DEVELOPMENT_DATABASE_URL
            else:
                raise ValueError(f"DIGICALX_DATABASE_URL is required in {self.environment}")

        if self.cors_origins is None:
            if self.environment == "development":
                self.cors_origins = DEVELOPMENT_CORS_ORIGINS
            elif self.environment == "test":
                self.cors_origins = "http://testserver"
            else:
                raise ValueError("DIGICALX_CORS_ORIGINS is required in production")
        origins = _parse_origins(self.cors_origins)
        if not origins:
            raise ValueError("DIGICALX_CORS_ORIGINS must contain at least one explicit origin")
        if "*" in origins:
            raise ValueError("DIGICALX_CORS_ORIGINS must not contain wildcard origins")

        if self.admin_bootstrap_enabled:
            if not self.admin_bootstrap_email or not self.admin_bootstrap_password:
                raise ValueError(
                    "Admin bootstrap requires DIGICALX_ADMIN_BOOTSTRAP_EMAIL and "
                    "DIGICALX_ADMIN_BOOTSTRAP_PASSWORD"
                )
            if len(self.admin_bootstrap_password) < 12 or _looks_like_placeholder(
                self.admin_bootstrap_password
            ):
                raise ValueError("Admin bootstrap password must be strong and non-placeholder")
        return self

    @property
    def cors_origin_list(self) -> list[str]:
        return list(_parse_origins(self.cors_origins or ""))


@lru_cache
def get_settings() -> Settings:
    return Settings()


def reset_settings_cache() -> None:
    get_settings.cache_clear()
