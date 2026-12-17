import pytest

from app import create_app


@pytest.fixture
def protected_client(monkeypatch):
    monkeypatch.setenv("APP_PASSWORD", "test-pass-123")
    app = create_app({"TESTING": True, "SQLALCHEMY_DATABASE_URI": "sqlite://"})
    return app.test_client()


@pytest.fixture
def open_client(monkeypatch):
    monkeypatch.delenv("APP_PASSWORD", raising=False)
    app = create_app({"TESTING": True, "SQLALCHEMY_DATABASE_URI": "sqlite://"})
    return app.test_client()


def test_protection_off_allows_everything(open_client):
    assert open_client.get("/dashboard").status_code == 200
    assert open_client.get("/api/events?start=2026-01-01&end=2026-01-02").status_code == 200


def test_page_redirects_to_login_when_protected(protected_client):
    res = protected_client.get("/schedule")
    assert res.status_code == 302
    assert "/login" in res.headers["Location"]


def test_api_returns_401_when_protected(protected_client):
    res = protected_client.get("/api/events?start=2026-01-01&end=2026-01-02")
    assert res.status_code == 401
    assert res.get_json()["error"]


def test_login_page_and_static_are_public(protected_client):
    assert protected_client.get("/login").status_code == 200
    assert protected_client.get("/static/css/style.css").status_code == 200


def test_wrong_password_rejected(protected_client):
    res = protected_client.post("/login", data={"password": "nope", "next": "/schedule"})
    assert res.status_code == 401
    assert protected_client.get("/schedule").status_code == 302


def test_correct_password_grants_access(protected_client):
    res = protected_client.post("/login", data={"password": "test-pass-123", "next": "/schedule"})
    assert res.status_code == 302
    assert res.headers["Location"].endswith("/schedule")
    assert protected_client.get("/schedule").status_code == 200
    assert protected_client.get("/api/events?start=2026-01-01&end=2026-01-02").status_code == 200


def test_logout_blocks_again(protected_client):
    protected_client.post("/login", data={"password": "test-pass-123"})
    protected_client.get("/logout")
    assert protected_client.get("/schedule").status_code == 302


def test_external_next_is_ignored(protected_client):
    res = protected_client.post("/login", data={"password": "test-pass-123", "next": "https://evil.example/"})
    assert res.status_code == 302
    assert "evil.example" not in res.headers["Location"]


def test_protocol_relative_next_is_ignored(protected_client):
    res = protected_client.post("/login", data={"password": "test-pass-123", "next": "//evil.example/"})
    assert "evil.example" not in res.headers["Location"]
