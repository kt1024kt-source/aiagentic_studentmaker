import json
from datetime import timedelta

from ai.client import AIUnavailable, ai_enabled, generate_json
from ai.log import write_log
from models import AILog, Assignment, Schedule
from services.assignments import URGENT_DAYS, d_day_label, days_left
from services.finance import today_totals
from services.recurrence import expand_schedules

TODAY_SCHEMA = {
    "type": "OBJECT",
    "properties": {
        "summary": {"type": "STRING", "description": "오늘 상태를 1~2문장으로"},
        "recommendation": {"type": "STRING", "description": "지금 할 일 1개를 구체적으로 한 문장"},
    },
    "required": ["summary", "recommendation"],
}


def today_facts(today):
    events = expand_schedules(Schedule.query.all(), today, today + timedelta(days=1))
    urgent = []
    for assignment in Assignment.query.order_by(Assignment.due_at).all():
        if assignment.is_done:
            continue
        days = days_left(assignment.due_at, today)
        if 0 <= days <= URGENT_DAYS:
            next_task = next((task.title for task in assignment.tasks if not task.done), None)
            urgent.append({
                "title": assignment.title,
                "d_day": d_day_label(assignment.due_at, today),
                "next_task": next_task,
            })
    return {
        "date": today.isoformat(),
        "schedules": [{"time": event["start"][11:16], "title": event["title"]} for event in events],
        "urgent_assignments": urgent,
        "today_spend": today_totals(today),
    }


def rule_summary(facts):
    """AI 없이 만드는 요약. 계산 결과를 문장으로만 옮긴다."""
    schedules = len(facts["schedules"])
    urgent = facts["urgent_assignments"]
    summary = f"오늘 일정 {schedules}건"
    summary += f", 마감 임박 과제 {len(urgent)}건이 있습니다." if urgent else "이고 급한 마감은 없습니다."
    if urgent:
        first = urgent[0]
        recommendation = f"「{first['title']}」 {first['d_day']}: 「{first['next_task'] or '다음 작업'}」부터 시작하세요."
    else:
        recommendation = "오늘은 여유가 있으니 다음 과제 계획을 미리 잡아 보세요."
    return {"summary": summary, "recommendation": recommendation}


def get_today(today):
    """AI TODAY. 하루 1회만 AI를 호출하고 나머지는 저장된 결과를 쓴다 (PRD 8.3)."""
    cached = AILog.query.filter_by(request_type="today").order_by(AILog.id.desc()).first()
    if cached and cached.created_at.date() == today:
        return {**json.loads(cached.result), "source": "cache"}

    facts = today_facts(today)
    if not ai_enabled():
        return {**rule_summary(facts), "source": "rule"}

    prompt = (
        f"다음은 오늘({today.isoformat()}) 대학생의 일정·마감·소비 데이터입니다. "
        "요약 1~2문장과 지금 할 일 추천 1개를 한국어로 쓰세요. 데이터에 없는 사실은 말하지 마세요.\n"
        + json.dumps(facts, ensure_ascii=False)
    )
    try:
        raw = generate_json(prompt, TODAY_SCHEMA)
    except AIUnavailable:
        return {**rule_summary(facts), "source": "rule"}

    result = {
        "summary": str(raw.get("summary", "")).strip(),
        "recommendation": str(raw.get("recommendation", "")).strip(),
    }
    if not result["summary"] or not result["recommendation"]:
        return {**rule_summary(facts), "source": "rule"}

    write_log("today", json.dumps(facts, ensure_ascii=False), json.dumps(result, ensure_ascii=False))
    return {**result, "source": "ai"}
