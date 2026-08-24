import os
import subprocess
import sys
from pathlib import Path


BACKEND_DIR = Path(__file__).resolve().parent.parent


def test_invalid_production_configuration_prevents_application_startup():
    env = os.environ.copy()
    env.update(
        {
            "DIGICALX_ENVIRONMENT": "production",
            "DIGICALX_JWT_SECRET": "",
            "DIGICALX_ACCESS_TOKEN_EXPIRE_MINUTES": "30",
            "DIGICALX_DATABASE_URL": "sqlite:///startup-validation.db",
            "DIGICALX_CORS_ORIGINS": "https://app.example.com",
            "DIGICALX_ADMIN_BOOTSTRAP_ENABLED": "false",
        }
    )
    result = subprocess.run(
        [sys.executable, "-c", "from app.main import app"],
        cwd=BACKEND_DIR,
        env=env,
        capture_output=True,
        text=True,
        check=False,
    )

    output = result.stdout + result.stderr
    assert result.returncode != 0
    assert "DIGICALX_JWT_SECRET is required in production" in output
    assert "input_value" not in output
