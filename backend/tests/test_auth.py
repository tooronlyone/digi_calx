import datetime

from jose import jwt

from app import auth
from app.settings import get_settings


def test_configured_jwt_creation_and_decoding_preserves_subject():
    token = auth.create_access_token({"sub": "42"})
    assert auth.decode_token(token)["sub"] == "42"
    settings = get_settings()
    assert jwt.decode(token, settings.jwt_secret, algorithms=[settings.jwt_algorithm])["sub"] == "42"


def test_expiration_is_calculated_from_timezone_aware_utc(monkeypatch):
    real_datetime = datetime.datetime
    observed = {}

    class TrackingDateTime(real_datetime):
        @classmethod
        def now(cls, tz=None):
            observed["timezone"] = tz
            return cls(2026, 1, 1, tzinfo=tz)

    monkeypatch.setattr(auth.datetime, "datetime", TrackingDateTime)
    token = auth.create_access_token({"sub": "7"}, expires_minutes=5)
    claims = jwt.get_unverified_claims(token)

    assert observed["timezone"] is datetime.timezone.utc
    assert claims["exp"] == int(real_datetime(2026, 1, 1, 0, 5, tzinfo=datetime.timezone.utc).timestamp())
