import re
from datetime import date

from ai.client import generate_json
from models import PRIORITIES

MAX_NOTICE_CHARS = 5000
MAX_TASKS = 20

NOTICE_SCHEMA = {
    "type": "OBJECT",
    "properties": {
        "title": {"type": "STRING", "description": "과제명"},
        "subject": {"type": "STRING", "description": "과목명, 없으면 빈 문자열"},
        "due_date": {"type": "STRING", "description": "마감 날짜 YYYY-MM-DD, 없으면 빈 문자열"},
        "due_time": {"type": "STRING", "description": "마감 시각 HH:MM (24시간제), 없으면 23:59"},
        "priority": {"type": "STRING", "enum": PRIORITIES},
        "description": {"type": "STRING", "description": "요구사항 요약"},
        "tasks": {
            "type": "ARRAY",
            "items": {
                "type": "OBJECT",
                "properties": {
                    "title": {"type": "STRING"},
                    "estimated_minutes": {"type": "INTEGER", "description": "예상 소요시간(분)"},
                },
                "required": ["title", "estimated_minutes"],
            },
        },
    },
    "required": ["title", "due_date", "due_time", "priority", "tasks"],
}


def build_prompt(notice, today):
    return f"""당신은 대학생의 과제 공지를 정리하는 도우미입니다.
오늘 날짜는 {today.isoformat()} 입니다.

규칙:
- 공지에 적힌 내용만 사용하고, 없는 정보는 지어내지 마세요. 모르는 값은 빈 문자열로 두세요.
- "다음 주 금요일", "이번 주 일요일" 같은 상대 날짜는 오늘 기준으로 YYYY-MM-DD로 바꾸세요.
- 체크리스트는 실제 작업 단계 3~8개로 나누고, 각 항목의 예상 소요시간(분)을 함께 적으세요.
- 우선순위는 마감 임박도와 분량을 보고 상/중/하 중 하나로 정하세요.

[과제 공지]
{notice}
"""


def analyze_notice(text, today=None, attachment=None):
    """과제 공지 텍스트나 첨부(이미지·PDF) → 과제 필드와 체크리스트 초안. 저장하지 않는다."""
    today = today or date.today()
    notice = (text or "")[:MAX_NOTICE_CHARS]
    if attachment and not notice:
        notice = "(첨부 파일에 있는 공지를 읽어 주세요)"
    raw = generate_json(build_prompt(notice, today), NOTICE_SCHEMA, attachment=attachment)
    return normalize_notice(raw)


def normalize_notice(raw):
    """AI 출력을 그대로 믿지 않고 형식을 정리한다. 확인 폼에서 사용자가 최종 수정한다."""
    due_date = _valid_date(raw.get("due_date", ""))
    due_time = _valid_time(raw.get("due_time", ""))
    priority = raw.get("priority") if raw.get("priority") in PRIORITIES else "중"

    tasks = []
    for item in (raw.get("tasks") or [])[:MAX_TASKS]:
        title = str(item.get("title", "")).strip()[:100]
        if not title:
            continue
        minutes = _clamp_minutes(item.get("estimated_minutes"))
        tasks.append({"title": title, "estimated_minutes": minutes})

    warnings = []
    if not due_date:
        warnings.append("마감 날짜를 공지에서 찾지 못했습니다. 직접 입력해 주세요.")
    if not tasks:
        warnings.append("체크리스트를 만들지 못했습니다. 직접 추가해 주세요.")

    return {
        "title": str(raw.get("title", "")).strip()[:100],
        "subject": str(raw.get("subject", "")).strip()[:50],
        "due_date": due_date,
        "due_time": due_time,
        "priority": priority,
        "description": str(raw.get("description", "")).strip(),
        "tasks": tasks,
        "warnings": warnings,
    }


def _valid_date(value):
    try:
        return date.fromisoformat(str(value)).isoformat()
    except ValueError:
        return ""


def _valid_time(value):
    if re.fullmatch(r"([01]\d|2[0-3]):[0-5]\d", str(value)):
        return str(value)
    return "23:59"


def _clamp_minutes(value):
    try:
        minutes = int(value)
    except (TypeError, ValueError):
        return 60
    return min(max(minutes, 0), 1440)
