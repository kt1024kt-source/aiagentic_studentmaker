import pytest

from app import create_app


@pytest.fixture(autouse=True)
def no_ai_key(monkeypatch):
    """테스트는 실제 Gemini를 호출하지 않도록 기본값 키를 지운다. 필요한 테스트에서만 다시 설정한다."""
    monkeypatch.delenv("GOOGLE_API_KEY", raising=False)


@pytest.fixture(autouse=True)
def no_password_protection(monkeypatch):
    """로컬 .env의 APP_PASSWORD 때문에 기존 테스트가 로그인 화면으로 가지 않도록 기본값을 끈다.
    로그인 테스트(test_auth.py)는 자체적으로 APP_PASSWORD를 설정한다."""
    monkeypatch.delenv("APP_PASSWORD", raising=False)


@pytest.fixture
def app():
    return create_app({"TESTING": True, "SQLALCHEMY_DATABASE_URI": "sqlite://"})


@pytest.fixture
def client(app):
    return app.test_client()
