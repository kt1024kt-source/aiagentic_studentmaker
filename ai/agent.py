from ai.client import CHAT_TIMEOUT_SECONDS, AIUnavailable, post_gemini
from ai.tools import DECLARATIONS, execute_tool
from models import WEEKDAY_NAMES

MAX_TOOL_CALLS = 5
HISTORY_TURNS = 10
MAX_MESSAGE_CHARS = 1000

CHAT_SUGGESTIONS = [
    "금요일까지 보고서 언제 하지?",
    "이번 주 마감 뭐 남았어?",
    "내일 빈 시간 알려줘",
    "이번 달 식비 얼마 썼어?",
    "오늘 뭐부터 하면 돼?",
]


def system_prompt(today):
    weekday = WEEKDAY_NAMES[today.weekday()]
    return f"""당신은 대학생의 생활 관리 도우미 「대학생 메이커 AI」입니다.
오늘은 {today.isoformat()} ({weekday}요일)입니다. 「내일」「금요일」 같은 상대 날짜는 이 날짜를 기준으로 계산하세요.

규칙:
- 일정, 과제, 소비, 빈 시간은 반드시 도구로 조회하세요. 기억이나 추측으로 숫자를 말하지 마세요.
- 빈 시간은 find_free_slots 결과만 사용하세요. 직접 시간을 계산하지 마세요.
- 과제 등록이나 작업 일정은 propose_ 도구로 제안만 하세요. 저장은 사용자가 승인합니다.
- 답변은 한국어로 간결하게 쓰세요. 도구 이름은 답변에 쓰지 말고, 마지막 줄에 근거 데이터를 한 문장으로만 밝히세요.
"""


def clean_messages(raw):
    """클라이언트가 보낸 대화를 정리한다. 최근 HISTORY_TURNS 턴만 쓰고, 마지막은 반드시 사용자 질문이어야 한다."""
    if not isinstance(raw, list):
        raise ValueError("메시지 형식이 올바르지 않습니다.")
    messages = []
    for item in raw:
        if not isinstance(item, dict):
            continue
        role = item.get("role")
        text = str(item.get("text") or "").strip()[:MAX_MESSAGE_CHARS]
        if role in ("user", "model") and text:
            messages.append({"role": role, "text": text})
    messages = messages[-HISTORY_TURNS:]
    if not messages or messages[-1]["role"] != "user":
        raise ValueError("질문을 입력해 주세요.")
    return messages


def _to_contents(messages):
    return [
        {"role": message["role"], "parts": [{"text": message["text"]}]}
        for message in messages
    ]


def _default_call(body):
    return post_gemini(body, timeout=CHAT_TIMEOUT_SECONDS)


def run_chat(messages, today, call_model=None):
    """모델 → 도구 호출 → 결과 전달을 반복한다. 도구 호출은 최대 MAX_TOOL_CALLS번."""
    call_model = call_model or _default_call
    contents = _to_contents(messages)
    sources, proposals = [], []
    tool_calls = 0

    while True:
        body = {
            "systemInstruction": {"parts": [{"text": system_prompt(today)}]},
            "contents": contents,
            "tools": [{"functionDeclarations": DECLARATIONS}],
        }
        payload = call_model(body)
        try:
            parts = payload["candidates"][0]["content"]["parts"]
        except (KeyError, IndexError, TypeError):
            raise AIUnavailable("AI 응답 형식이 올바르지 않습니다.")

        calls = [part["functionCall"] for part in parts if "functionCall" in part]
        remaining = MAX_TOOL_CALLS - tool_calls
        if not calls or remaining <= 0:
            reply = "".join(part.get("text", "") for part in parts).strip()
            return {
                "reply": reply or "답변을 만들지 못했습니다. 질문을 조금 바꿔 다시 물어봐 주세요.",
                "sources": sources,
                "proposals": proposals,
            }

        calls = calls[:remaining]
        tool_calls += len(calls)
        contents.append({"role": "model", "parts": parts})

        responses = []
        for call in calls:
            result, source, proposal = execute_tool(call.get("name"), call.get("args"), today)
            if source:
                sources.append(source)
            if proposal:
                proposals.append(proposal)
            responses.append({"functionResponse": {"name": call.get("name"), "response": result}})
        contents.append({"role": "user", "parts": responses})
