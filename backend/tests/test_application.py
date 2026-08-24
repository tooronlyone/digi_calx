from fastapi.testclient import TestClient

from app.main import app


def test_cors_middleware_uses_configured_allowlist():
    with TestClient(app) as client:
        allowed = client.options(
            "/auth/me",
            headers={
                "Origin": "http://testserver",
                "Access-Control-Request-Method": "GET",
            },
        )
        denied = client.options(
            "/auth/me",
            headers={
                "Origin": "https://untrusted.example",
                "Access-Control-Request-Method": "GET",
            },
        )
    assert allowed.headers["access-control-allow-origin"] == "http://testserver"
    assert "access-control-allow-origin" not in denied.headers


def test_existing_register_and_json_login_behavior():
    payload = {
        "full_name": "Module Test User",
        "email": "module-test@example.com",
        "password": "TestUserPassword!",
        "org_name": "Module Test Factory",
        "org_type": "factory",
        "city": "Lahore",
    }
    with TestClient(app) as client:
        registered = client.post("/auth/register", json=payload)
        logged_in = client.post(
            "/auth/login-json",
            json={"email": payload["email"], "password": payload["password"]},
        )
        oauth_logged_in = client.post(
            "/auth/login",
            data={"username": payload["email"], "password": payload["password"]},
        )

    assert registered.status_code == 200
    assert registered.json()["token_type"] == "bearer"
    assert registered.json()["user"]["email"] == payload["email"]
    assert logged_in.status_code == 200
    assert logged_in.json()["user"]["email"] == payload["email"]
    assert oauth_logged_in.status_code == 200
    assert oauth_logged_in.json()["user"]["email"] == payload["email"]
