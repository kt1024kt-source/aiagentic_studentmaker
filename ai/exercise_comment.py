import json

from ai.client import AIUnavailable, ai_enabled, generate_json
from ai.log import write_log

COMMENT_SCHEMA = {
    "type": "OBJECT",
    "properties": {"comment": {"type": "STRING", "description": "주간 활동 요약 2~3문장"}},
    "required": ["comment"],
}


def exercise_comment(summary, trend_data):
    """주간 운동 집계에 대한 짧은 코멘트. AI를 쓸 수 없으면 None."""
    if not ai_enabled():
        return None

    facts = {"week": summary, "trend": trend_data}
    prompt = (
        "다음은 대학생의 주간 운동 기록입니다. 계산은 끝났습니다. 숫자를 바꾸지 말고 "
        "이번 주 횟수와 시간, 지난 주보다 나아진 점이나 빠진 점, 다음 주 한 가지 제안을 "
        "2~3문장 한국어로 쓰세요. 데이터에 없는 내용은 말하지 마세요.\n"
        + json.dumps(facts, ensure_ascii=False)
    )
    try:
        raw = generate_json(prompt, COMMENT_SCHEMA)
    except AIUnavailable:
        return None

    comment = str(raw.get("comment", "")).strip()
    if not comment:
        return None
    write_log("exercise", f"{summary['week_start']} 주간 운동 요약", comment)
    return comment
