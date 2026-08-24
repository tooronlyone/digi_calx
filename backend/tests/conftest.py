import os
import sys
from pathlib import Path


BACKEND_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BACKEND_DIR))
TEST_DATABASE = Path(__file__).resolve().parent / ".test-digi-calx.db"
if TEST_DATABASE.exists():
    TEST_DATABASE.unlink()

# These are established before application modules are imported. Tests never use
# the developer database or a machine-local .env configuration.
os.environ["DIGICALX_ENVIRONMENT"] = "test"
os.environ["DIGICALX_JWT_SECRET"] = "test-only-signing-secret-with-at-least-32-characters"
os.environ["DIGICALX_ACCESS_TOKEN_EXPIRE_MINUTES"] = "60"
os.environ["DIGICALX_DATABASE_URL"] = f"sqlite:///{TEST_DATABASE.as_posix()}"
os.environ["DIGICALX_CORS_ORIGINS"] = "http://testserver"
os.environ["DIGICALX_ADMIN_BOOTSTRAP_ENABLED"] = "false"


def pytest_sessionfinish(session, exitstatus):
    from app.database import engine

    engine.dispose()
    if TEST_DATABASE.exists():
        TEST_DATABASE.unlink()
