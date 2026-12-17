from ai.client import AIUnavailable, ai_enabled, generate_json

EXPLAIN_SCHEMA = {
    "type": "OBJECT",
    "properties": {
        "summary": {"type": "STRING", "description": "전체 계획을 한두 문장으로 요약"},
        "reasons": {
            "type": "ARRAY",
            "items": {"type": "STRING"},
            "description": "작업 블록마다 왜 그 시간에 잡았는지 한 문장씩",
        },
    },
    "required": ["summary", "reasons"],
}


def build_prompt(title, due_label, plan_json):
    blocks = [f"- {block['label']} : {block['title']} ({block['minutes']}분)" for block in plan_json["blocks"]]
    shortfall = [f"- {item['title']} : {item['minutes']}분 부족" for item in plan_json["shortfall"]]
    block_text = "\n".join(blocks) or "- 없음"
    shortfall_text = "\n".join(shortfall) or "- 없음"
    return f"""다음은 과제 「{title}」(마감 {due_label})의 작업 계획입니다.
계산은 이미 끝났습니다. 시간이나 항목을 바꾸지 말고, 사용자에게 보여 줄 설명만 한국어로 쓰세요.

[배치된 작업 블록]
{block_text}

[부족한 시간]
{shortfall_text}

요청: 전체 요약 한두 문장, 블록마다 근거 한 문장. 부족한 시간이 있으면 우선순위 조정을 한 문장으로 제안하세요.
"""


def explain_plan(title, due_label, plan_json):
    """계획 설명을 AI로 쓴다. AI를 쓸 수 없으면 None을 돌려주고, 호출하는 쪽은 규칙 기반 근거를 쓴다."""
    if not ai_enabled():
        return None
    try:
        raw = generate_json(build_prompt(title, due_label, plan_json), EXPLAIN_SCHEMA)
    except AIUnavailable:
        return None
    reasons = [str(text).strip() for text in raw.get("reasons", []) if str(text).strip()]
    summary = str(raw.get("summary", "")).strip()
    return {"summary": summary, "reasons": reasons}
