import pytest

from app import create_app


@pytest.fixture(autouse=True)
def no_ai_key(monkeypatch):
    """테스트가 실제 Gemini를 호출하지 않도록 기본은 키를 지운다. 필요한 테스트에서만 다시 설정한다."""
    monkeypatch.delenv("GOOGLE_API_KEY", raising=False)


@pytest.fixture
def app():
    return create_app({"TESTING": True, "SQLALCHEMY_DATABASE_URI": "sqlite://"})


@pytest.fixture
def client(app):
    return app.test_client()
