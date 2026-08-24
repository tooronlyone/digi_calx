import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app import auth, models
from app.main import bootstrap_admin
from app.settings import Settings


def bootstrap_settings(**overrides):
    values = {
        "environment": "test",
        "jwt_secret": "isolated-test-secret-with-more-than-32-characters",
        "access_token_expire_minutes": 60,
        "database_url": "sqlite:///:memory:",
        "cors_origins": "http://testserver",
        "admin_bootstrap_enabled": True,
        "admin_bootstrap_email": "bootstrap@example.com",
        "admin_bootstrap_password": "UniqueBootstrapPassword-2026!",
        "_env_file": None,
    }
    values.update(overrides)
    return Settings(**values)


@pytest.fixture
def db():
    engine = create_engine("sqlite:///:memory:", connect_args={"check_same_thread": False})
    models.Base.metadata.create_all(engine)
    session = sessionmaker(bind=engine)()
    try:
        yield session
    finally:
        session.close()
        engine.dispose()


def test_admin_bootstrap_disabled(db):
    settings = bootstrap_settings(admin_bootstrap_enabled=False)
    assert bootstrap_admin(db, settings) is None
    assert db.query(models.User).count() == 0


def test_first_creation_and_repeated_bootstrap_are_idempotent(db):
    settings = bootstrap_settings()
    first = bootstrap_admin(db, settings)
    second = bootstrap_admin(db, settings)
    assert first.id == second.id
    assert db.query(models.User).filter(models.User.is_admin == True).count() == 1  # noqa: E712


def test_existing_admin_password_is_not_overwritten(db):
    initial = bootstrap_settings()
    admin = bootstrap_admin(db, initial)
    original_hash = admin.hashed_password

    changed = bootstrap_settings(admin_bootstrap_password="AnotherUniquePassword-2026!")
    returned = bootstrap_admin(db, changed)
    assert returned.hashed_password == original_hash
    assert auth.verify_password("UniqueBootstrapPassword-2026!", returned.hashed_password)


def test_configured_email_belonging_to_non_admin_fails_safely(db):
    db.add(
        models.User(
            email="bootstrap@example.com",
            hashed_password=auth.hash_password("OrdinaryUserPassword!"),
            full_name="Ordinary User",
            role="admin",
            is_admin=False,
        )
    )
    db.commit()

    with pytest.raises(RuntimeError, match="non-admin user"):
        bootstrap_admin(db, bootstrap_settings())
    assert db.query(models.User).count() == 1
