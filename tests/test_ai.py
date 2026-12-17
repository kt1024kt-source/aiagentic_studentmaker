import urllib.error
from datetime import date

import pytest

from ai import client as ai_client
from ai import explain, notice
from ai.client import AIUnavailable, generate_json
from ai.notice import normalize_notice
from db import db
from models import Assignment


def fake_notice(**overrides):
    data = {
        "title": "장서평가 보고서",
        "subject": "교양 글쓰기",
        "due_date": "2026-12-11",
        "due_time": "18:00",
        "priority": "상",
        "description": "책 한 권 선택",
        "tasks": [
            {"title": "자료 조사", "estimated_minutes": 120},
            {"title": "초안 작성", "estimated_minutes": 180},
        ],
    }
    data.update(overrides)
    return data


# ----- 공지 정리 (정규화) -----

def test_normalize_fixes_invalid_values():
    result = normalize_notice({
        "title": "  과제  ",
        "due_date": "내일",
        "due_time": "25:99",
        "priority": "최상",
        "tasks": [{"title": "", "estimated_minutes": 30}, {"title": "A", "estimated_minutes": 99999}],
    })

    assert result["title"] == "과제"
    assert result["due_date"] == ""
    assert result["due_time"] == "23:59"
    assert result["priority"] == "중"
    assert result["tasks"] == [{"title": "A", "estimated_minutes": 1440}]
    assert any("마감 날짜" in warning for warning in result["warnings"])


def test_analyze_notice_uses_model_output(monkeypatch):
    monkeypatch.setenv("GOOGLE_API_KEY", "test-key")
    monkeypatch.setattr(notice, "generate_json", lambda prompt, schema, **kwargs: fake_notice())

    result = notice.analyze_notice("공지 본문", today=date(2026, 12, 4))

    assert result["due_date"] == "2026-12-11"
    assert [t["title"] for t in result["tasks"]] == ["자료 조사", "초안 작성"]
    assert result["warnings"] == []


def test_prompt_contains_today_for_relative_dates():
    prompt = notice.build_prompt("다음 주 금요일까지 제출", date(2026, 12, 4))
    assert "2026-12-04" in prompt


# ----- Gemini 호출 래퍼 -----

def test_generate_json_without_key_raises(monkeypatch):
    monkeypatch.delenv("GOOGLE_API_KEY", raising=False)
    with pytest.raises(AIUnavailable):
        generate_json("hi", {})


def test_generate_json_retries_once_then_gives_up(monkeypatch):
    monkeypatch.setenv("GOOGLE_API_KEY", "test-key")
    calls = []

    def failing_urlopen(*args, **kwargs):
        calls.append(1)
        raise urllib.error.URLError("network down")

    monkeypatch.setattr(ai_client.urllib.request, "urlopen", failing_urlopen)

    with pytest.raises(AIUnavailable) as info:
        generate_json("hi", {})

    assert len(calls) == 2  # 최초 1회 + 재시도 1회
    assert "test-key" not in str(info.value)


# ----- 화면·API -----

def test_notice_api_without_key_returns_503(client):
    res = client.post("/api/ai/notice", json={"text": "공지"})
    assert res.status_code == 503


def test_notice_api_requires_text(client, monkeypatch):
    monkeypatch.setenv("GOOGLE_API_KEY", "test-key")
    res = client.post("/api/ai/notice", json={"text": "  "})
    assert res.status_code == 400


def test_notice_api_returns_draft(client, monkeypatch):
    monkeypatch.setenv("GOOGLE_API_KEY", "test-key")
    monkeypatch.setattr(notice, "generate_json", lambda prompt, schema, **kwargs: fake_notice())

    res = client.post("/api/ai/notice", json={"text": "공지"})

    assert res.status_code == 200
    assert res.get_json()["title"] == "장서평가 보고서"


def test_confirm_form_saves_assignment_with_tasks(app, client):
    res = client.post("/api/assignments", json={
        "title": "AI 과제",
        "subject": "수학",
        "due_date": "2026-12-11",
        "due_time": "18:00",
        "priority": "중",
        "description": "",
        "tasks": [{"title": "문제 풀이", "estimated_minutes": 90}],
        "ai_generated": True,
        "source_text": "공지 원문",
    })
    assert res.status_code == 201

    with app.app_context():
        assignment = db.session.get(Assignment, res.get_json()["id"])
        assert assignment.ai_generated is True
        assert assignment.source_text == "공지 원문"
        assert [(t.title, t.estimated_minutes) for t in assignment.tasks] == [("문제 풀이", 90)]


def test_ai_page_shows_notice_when_no_key(client):
    page = client.get("/assignments/ai").get_data(as_text=True)
    assert "GOOGLE_API_KEY" in page
    assert "notice-text" not in page


def test_ai_page_shows_input_when_key_set(client, monkeypatch):
    monkeypatch.setenv("GOOGLE_API_KEY", "test-key")
    page = client.get("/assignments/ai").get_data(as_text=True)
    assert "notice-text" in page


# ----- 계획 설명 (AI-2) -----

def test_explain_returns_none_without_key():
    assert explain.explain_plan("과제", "12/11 18:00", {"blocks": [], "shortfall": []}) is None


def test_explain_falls_back_when_ai_fails(monkeypatch):
    monkeypatch.setenv("GOOGLE_API_KEY", "test-key")

    def unavailable(prompt, schema):
        raise AIUnavailable("down")

    monkeypatch.setattr(explain, "generate_json", unavailable)
    assert explain.explain_plan("과제", "12/11 18:00", {"blocks": [{"label": "x", "title": "y", "minutes": 30}], "shortfall": []}) is None


def test_plan_endpoint_includes_ai_explanation(client, monkeypatch):
    res = client.post("/assignments/new", data={
        "title": "설명 테스트", "subject": "", "due_date": "2030-01-10", "due_time": "23:59",
        "priority": "중", "description": "",
    })
    assignment_id = int(res.headers["Location"].rstrip("/").split("/")[-1])
    client.post(f"/api/assignments/{assignment_id}/tasks", json={"title": "A", "estimated_minutes": 60})

    monkeypatch.setenv("GOOGLE_API_KEY", "test-key")
    monkeypatch.setattr(explain, "generate_json", lambda prompt, schema: {
        "summary": "빈 시간에 나눠 배치했습니다.",
        "reasons": ["A는 가장 이른 빈 시간에 잡았습니다."],
    })

    body = client.post(f"/api/assignments/{assignment_id}/plan").get_json()

    assert body["explanation"]["summary"] == "빈 시간에 나눠 배치했습니다."
    assert body["reasons"]  # 계산 근거는 항상 함께 온다
