import json

from ai.client import AIUnavailable, ai_enabled, generate_json
from ai.log import write_log

COMMENT_SCHEMA = {
    "type": "OBJECT",
    "properties": {"comment": {"type": "STRING", "description": "소비 특징 요약 3문장 이내"}},
    "required": ["comment"],
}


def finance_comment(summary):
    """월 소비 집계에 대한 한두 문장 코멘트. AI를 쓸 수 없으면 None."""
    if not ai_enabled():
        return None

    facts = {key: summary[key] for key in (
        "month", "income", "expense", "budget", "budget_usage_percent",
        "by_category", "previous_expense", "change",
    )}
    prompt = (
        "다음은 대학생의 월 소비 집계입니다. 계산은 끝났습니다. 숫자를 바꾸지 말고, "
        "많이 쓴 카테고리, 전월 대비 증감, 예산 대비 상태를 3문장 이내 한국어로 짚어 주세요. "
        "데이터에 없는 내용은 말하지 마세요.\n"
        + json.dumps(facts, ensure_ascii=False)
    )
    try:
        raw = generate_json(prompt, COMMENT_SCHEMA)
    except AIUnavailable:
        return None

    comment = str(raw.get("comment", "")).strip()
    if not comment:
        return None
    write_log("finance", f"{summary['month']} 소비 요약", comment)
    return comment
