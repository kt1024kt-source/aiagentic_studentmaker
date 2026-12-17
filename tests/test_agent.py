import json
from datetime import date, datetime

import pytest

from ai import finance_comment as finance_comment_module
from ai import today as today_module
from ai.agent import MAX_TOOL_CALLS, clean_messages, run_chat
from ai.client import AIUnavailable
from ai.tools import execute_tool
from db import db
from models import AILog, Assignment, AssignmentTask, Schedule
from services.finance import month_summary, parse_month

TODAY = date(2030, 1, 10)


def text_part(text):
    return {"text": text}


def call_part(name, args=None):
    return {"functionCall": {"name": name, "args": args or {}}}


def scripted(*turns):
    """모델 응답을 순서대로 돌려주는 가짜 호출. 보낸 요청 본문도 기록한다."""
    queue = list(turns)
    sent = []

    def call(body):
        sent.append(body)
        parts = queue.pop(0)
        return {"candidates": [{"content": {"parts": parts}}]}

    call.sent = sent
    return call


def user(text):
    return [{"role": "user", "text": text}]


# ----- 대화 루프 -----

def test_tool_result_is_passed_back_and_reply_returned(app):
    with app.app_context():
        db.session.add(Schedule(
            title="자료구조", start_at=datetime(2030, 1, 10, 10, 0), end_at=datetime(2030, 1, 10, 11, 30),
            type="수업", is_fixed=False, repeat_weekdays="", exception_dates="", color="#000000", memo="",
        ))
        db.session.commit()

        call = scripted(
            [call_part("get_schedules", {"from": "2030-01-10", "to": "2030-01-10"})],
            [text_part("오늘 10시에 자료구조 수업이 있습니다.")],
        )
        result = run_chat(user("오늘 일정?"), TODAY, call_model=call)

    assert result["reply"] == "오늘 10시에 자료구조 수업이 있습니다."
    assert result["sources"] == ["일정 2030-01-10~2030-01-10"]
    second_request = json.dumps(call.sent[1], ensure_ascii=False)
    assert "자료구조" in second_request  # 도구 결과가 모델에게 전달되었는지


def test_system_prompt_contains_today_and_weekday(app):
    with app.app_context():
        call = scripted([text_part("안녕하세요")])
        run_chat(user("안녕"), TODAY, call_model=call)
    system = call.sent[0]["systemInstruction"]["parts"][0]["text"]
    assert "2030-01-10" in system
    assert "목요일" in system  # 2030-01-10은 목요일


def test_tool_calls_are_capped(app):
    with app.app_context():
        endless = [[call_part("get_assignments", {"status": "all"})] for _ in range(MAX_TOOL_CALLS + 3)]
        call = scripted(*endless)
        result = run_chat(user("계속"), TODAY, call_model=call)

    assert len(call.sent) == MAX_TOOL_CALLS + 1
    assert result["reply"].startswith("답변을 만들지 못했습니다")


def test_unknown_tool_returns_error_without_crashing(app):
    with app.app_context():
        call = scripted([call_part("delete_everything")], [text_part("완료")])
        result = run_chat(user("삭제해줘"), TODAY, call_model=call)
    assert result["reply"] == "완료"
    assert "알 수 없는 도구" in json.dumps(call.sent[1], ensure_ascii=False)


def test_bad_date_argument_is_reported_to_model(app):
    with app.app_context():
        call = scripted(
            [call_part("get_schedules", {"from": "내일", "to": "모레"})],
            [text_part("날짜를 다시 알려 주세요.")],
        )
        result = run_chat(user("내일 일정"), TODAY, call_model=call)
    assert result["sources"] == []
    assert "날짜 형식" in json.dumps(call.sent[1], ensure_ascii=False)


def test_range_limit_is_enforced(app):
    with app.app_context():
        result, source, proposal = execute_tool(
            "get_schedules", {"from": "2030-01-01", "to": "2030-03-01"}, TODAY
        )
    assert "최대 31일" in result["error"]
    assert source is None and proposal is None


def test_free_slots_tool_uses_sleep_window(app):
    with app.app_context():
        result, source, _ = execute_tool(
            "find_free_slots", {"from": "2030-01-10", "to": "2030-01-10", "min_minutes": 60}, TODAY
        )
    assert result["free_slots"] == [
        {"start": "2030-01-10T07:00", "end": "2030-01-10T23:00", "minutes": 960},
    ]


# ----- 제안 카드 (저장은 하지 않음) -----

def test_propose_assignment_returns_card_without_saving(app):
    with app.app_context():
        call = scripted(
            [call_part("propose_assignment", {
                "title": "장서평가 보고서", "subject": "교양", "due_date": "2030-01-14",
                "due_time": "18:00", "priority": "상",
                "tasks": [{"title": "자료 조사", "estimated_minutes": 120}],
            })],
            [text_part("등록을 제안했습니다.")],
        )
        result = run_chat(user("공지 등록해줘"), TODAY, call_model=call)

        assert Assignment.query.count() == 0
    assert len(result["proposals"]) == 1
    card = result["proposals"][0]
    assert card["kind"] == "assignment"
    assert card["payload"]["due_date"] == "2030-01-14"
    assert card["payload"]["ai_generated"] is True


def test_propose_assignment_rejects_invalid_date(app):
    with app.app_context():
        call = scripted(
            [call_part("propose_assignment", {"title": "x", "due_date": "다음 주"})],
            [text_part("날짜를 알려 주세요.")],
        )
        result = run_chat(user("등록"), TODAY, call_model=call)
    assert result["proposals"] == []


def test_propose_work_plan_returns_blocks_without_saving(app):
    with app.app_context():
        assignment = Assignment(title="계획 과제", subject="", due_at=datetime(2030, 1, 12, 23, 59), priority="중")
        assignment.tasks = [AssignmentTask(title="설계", position=0, estimated_minutes=60)]
        db.session.add(assignment)
        db.session.commit()
        assignment_id = assignment.id

        call = scripted(
            [call_part("propose_work_plan", {"assignment_id": assignment_id})],
            [text_part("작업 일정을 제안했습니다.")],
        )
        result = run_chat(user("작업 일정 잡아줘"), TODAY, call_model=call)

        from models import WorkBlock
        assert WorkBlock.query.count() == 0

    card = result["proposals"][0]
    assert card["kind"] == "work_plan"
    assert card["assignment_id"] == assignment_id
    assert card["blocks"][0]["task_id"] is not None


# ----- 입력 정리 -----

def test_clean_messages_requires_user_last():
    with pytest.raises(ValueError):
        clean_messages([{"role": "user", "text": "질문"}, {"role": "model", "text": "답"}])


def test_clean_messages_keeps_last_ten_and_drops_junk():
    raw = [{"role": "user", "text": f"q{i}"} for i in range(15)] + [{"role": "bot", "text": "x"}, "junk"]
    raw.append({"role": "user", "text": "  마지막  "})
    cleaned = clean_messages(raw)
    assert len(cleaned) == 10
    assert cleaned[-1] == {"role": "user", "text": "마지막"}


# ----- HTTP 엔드포인트 -----

def test_chat_without_key_returns_503(client):
    res = client.post("/api/ai/chat", json={"messages": [{"role": "user", "text": "안녕"}]})
    assert res.status_code == 503


def test_chat_rejects_message_without_question(client):
    res = client.post("/api/ai/chat", json={"messages": [{"role": "model", "text": "안녕"}]})
    assert res.status_code == 400


def test_feedback_is_logged(app, client):
    res = client.post("/api/ai/feedback", json={"kind": "assignment", "title": "보고서", "approved": True})
    assert res.status_code == 204
    with app.app_context():
        log = AILog.query.filter_by(request_type="feedback").one()
        assert log.approved is True


# ----- AI TODAY -----

def test_today_without_key_uses_rule_summary(app):
    with app.app_context():
        result = today_module.get_today(TODAY)
        assert result["source"] == "rule"
        assert AILog.query.count() == 0  # 규칙 기반 결과는 저장하지 않는다


def test_today_is_cached_per_day(app, monkeypatch):
    monkeypatch.setenv("GOOGLE_API_KEY", "test-key")
    calls = []

    def fake(prompt, schema):
        calls.append(1)
        return {"summary": "오늘은 바쁩니다.", "recommendation": "보고서 초안부터 쓰세요."}

    monkeypatch.setattr(today_module, "generate_json", fake)
    with app.app_context():
        first = today_module.get_today(date.today())
        second = today_module.get_today(date.today())

    assert first["source"] == "ai"
    assert second["source"] == "cache"
    assert second["summary"] == "오늘은 바쁩니다."
    assert len(calls) == 1


def test_today_falls_back_when_ai_fails(app, monkeypatch):
    monkeypatch.setenv("GOOGLE_API_KEY", "test-key")

    def down(prompt, schema):
        raise AIUnavailable("down")

    monkeypatch.setattr(today_module, "generate_json", down)
    with app.app_context():
        result = today_module.get_today(date.today())
    assert result["source"] == "rule"


# ----- 소비 코멘트 -----

def test_finance_comment_none_without_key():
    assert finance_comment_module.finance_comment({"month": "2026-09", "expense": 0}) is None


def test_finance_comment_none_when_ai_fails(app, monkeypatch):
    monkeypatch.setenv("GOOGLE_API_KEY", "test-key")

    def down(prompt, schema):
        raise AIUnavailable("down")

    monkeypatch.setattr(finance_comment_module, "generate_json", down)
    with app.app_context():
        summary = month_summary(parse_month("2026-09"))
        assert finance_comment_module.finance_comment(summary) is None


def test_finance_summary_endpoint_without_key_still_returns_summary(client):
    res = client.post("/api/ai/finance-summary", json={"month": "2026-09"})
    body = res.get_json()
    assert res.status_code == 200
    assert body["summary"]["month"] == "2026-09"
    assert body["comment"] is None
