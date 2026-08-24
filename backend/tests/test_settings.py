import pytest
from pydantic import ValidationError

from app.settings import DEVELOPMENT_DATABASE_URL, Settings, get_settings, reset_settings_cache


STRONG_SECRET = "a-strong-production-secret-with-more-than-32-random-chars"


def build_settings(**overrides):
    values = {
        "environment": "test",
        "jwt_secret": "isolated-test-secret-with-more-than-32-characters",
        "access_token_expire_minutes": 60,
        "database_url": "sqlite:///:memory:",
        "cors_origins": "http://testserver",
        "_env_file": None,
    }
    values.update(overrides)
    return Settings(**values)


def test_valid_development_settings_generate_process_local_secret():
    settings = Settings(
        environment="development",
        jwt_secret=None,
        access_token_expire_minutes=None,
        database_url=None,
        cors_origins=None,
        _env_file=None,
    )
    assert len(settings.jwt_secret) >= 32
    assert settings.database_url == DEVELOPMENT_DATABASE_URL
    assert settings.cors_origin_list == ["http://localhost:5173", "http://127.0.0.1:5173"]


def test_valid_test_settings():
    settings = build_settings()
    assert settings.environment == "test"
    assert settings.database_url == "sqlite:///:memory:"


def test_settings_cache_can_be_reset_safely(monkeypatch):
    reset_settings_cache()
    first = get_settings()
    monkeypatch.setenv("DIGICALX_ACCESS_TOKEN_EXPIRE_MINUTES", "61")
    assert get_settings() is first
    reset_settings_cache()
    assert get_settings().access_token_expire_minutes == 61
    reset_settings_cache()


def test_invalid_environment_name():
    with pytest.raises(ValidationError, match="environment"):
        build_settings(environment="staging")


@pytest.mark.parametrize(
    "secret",
    [None, "short", "replace-this-default-secret-with-a-real-value"],
)
def test_production_rejects_missing_weak_or_placeholder_secret(secret):
    with pytest.raises(ValidationError, match="DIGICALX_JWT_SECRET"):
        build_settings(
            environment="production",
            jwt_secret=secret,
            database_url="sqlite:///production.db",
            cors_origins="https://app.example.com",
        )


def test_validation_error_does_not_expose_rejected_secret():
    rejected_secret = "replace-this-private-value-before-production"
    with pytest.raises(ValidationError) as exc_info:
        build_settings(
            environment="production",
            jwt_secret=rejected_secret,
            database_url="sqlite:///production.db",
            cors_origins="https://app.example.com",
        )
    assert rejected_secret not in str(exc_info.value)
    assert "input_value" not in str(exc_info.value)


@pytest.mark.parametrize("lifetime", [0, -1])
def test_invalid_token_lifetime(lifetime):
    with pytest.raises(ValidationError, match="must be positive"):
        build_settings(access_token_expire_minutes=lifetime)


@pytest.mark.parametrize("origins", ["", "*", "not-an-origin", "https://ok.example/path"])
def test_production_rejects_empty_wildcard_or_malformed_cors(origins):
    with pytest.raises(ValidationError, match="CORS|origin"):
        build_settings(
            environment="production",
            jwt_secret=STRONG_SECRET,
            database_url="sqlite:///production.db",
            cors_origins=origins,
        )


def test_enabled_bootstrap_requires_complete_credentials():
    with pytest.raises(ValidationError, match="Admin bootstrap requires"):
        build_settings(admin_bootstrap_enabled=True)
