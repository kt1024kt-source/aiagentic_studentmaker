import io
import json
import urllib.error

import pytest

from services import weather as weather_module


@pytest.fixture(autouse=True)
def reset_cache():
    weather_module._cache.update(at=0.0, data=None)
    yield
    weather_module._cache.update(at=0.0, data=None)


def fake_response(payload):
    return io.BytesIO(json.dumps(payload).encode("utf-8"))


def test_parses_temperature_and_description(monkeypatch):
    payload = {"current": {"temperature_2m": 14.8, "weather_code": 3}}
    monkeypatch.setattr(weather_module.urllib.request, "urlopen", lambda *a, **k: fake_response(payload))

    data = weather_module.current_weather()

    assert data == {"place": "부산대 부근", "temperature": 15, "code": 3, "description": "흐림"}


def test_unknown_code_has_generic_text(monkeypatch):
    payload = {"current": {"temperature_2m": -2.0, "weather_code": 999}}
    monkeypatch.setattr(weather_module.urllib.request, "urlopen", lambda *a, **k: fake_response(payload))

    assert weather_module.current_weather()["description"] == "날씨"


def test_network_error_returns_none(monkeypatch):
    def down(*args, **kwargs):
        raise urllib.error.URLError("offline")

    monkeypatch.setattr(weather_module.urllib.request, "urlopen", down)
    assert weather_module.current_weather() is None


def test_result_is_cached_for_30_minutes(monkeypatch):
    calls = []

    def once(*args, **kwargs):
        calls.append(1)
        return fake_response({"current": {"temperature_2m": 5, "weather_code": 0}})

    monkeypatch.setattr(weather_module.urllib.request, "urlopen", once)
    weather_module.current_weather()
    weather_module.current_weather()

    assert len(calls) == 1


def test_failure_is_not_cached(monkeypatch):
    def down(*args, **kwargs):
        raise TimeoutError()

    monkeypatch.setattr(weather_module.urllib.request, "urlopen", down)
    assert weather_module.current_weather() is None
    assert weather_module._cache["data"] is None


def test_api_returns_503_when_unavailable(client, monkeypatch):
    monkeypatch.setattr("routes.api.current_weather", lambda: None)
    assert client.get("/api/weather").status_code == 503


def test_api_returns_weather(client, monkeypatch):
    monkeypatch.setattr("routes.api.current_weather", lambda: {"place": "부산대 부근", "temperature": 3,
                                                              "code": 0, "description": "맑음"})
    body = client.get("/api/weather").get_json()
    assert body["temperature"] == 3


def test_dashboard_has_weather_slot(client):
    page = client.get("/dashboard").get_data(as_text=True)
    assert 'id="weather"' in page
