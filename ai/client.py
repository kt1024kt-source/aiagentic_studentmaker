import base64
import json
import os
import urllib.error
import urllib.request

GEMINI_URL = "https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
DEFAULT_MODEL = "gemini-3.5-flash-lite"  # gemini-2.5-flash는 신규 키에서 404 (2026-12 확인)
# 서버리스 함수 시간 제한을 넘지 않도록 짧게 둔다 (PRD 8.3)
TIMEOUT_SECONDS = 12
CHAT_TIMEOUT_SECONDS = 15


class AIUnavailable(Exception):
    """키가 없거나 AI 응답을 얻지 못했을 때. 호출하는 쪽은 수동 입력이나 규칙 기반 결과로 넘어간다."""


def ai_enabled():
    return bool(os.environ.get("GOOGLE_API_KEY"))


def post_gemini(body, timeout=TIMEOUT_SECONDS, retries=1):
    """Gemini generateContent를 호출하고 응답 JSON을 돌려준다. 실패하면 retries번 재시도 후 AIUnavailable."""
    key = os.environ.get("GOOGLE_API_KEY")
    if not key:
        raise AIUnavailable("GOOGLE_API_KEY가 설정되지 않았습니다.")

    model = os.environ.get("GEMINI_MODEL", DEFAULT_MODEL)
    data = json.dumps(body).encode("utf-8")

    last_error = None
    for _ in range(retries + 1):
        request = urllib.request.Request(
            GEMINI_URL.format(model=model),
            data=data,
            headers={"Content-Type": "application/json", "x-goog-api-key": key},
            method="POST",
        )
        try:
            with urllib.request.urlopen(request, timeout=timeout) as response:
                return json.load(response)
        except (urllib.error.URLError, TimeoutError, ValueError) as error:
            # 오류 메시지에는 키를 넣지 않는다
            last_error = error.__class__.__name__
    raise AIUnavailable(f"AI 응답을 받지 못했습니다 ({last_error}).")


def generate_json(prompt, schema, retries=1, attachment=None):
    """프롬프트를 보내고 스키마에 맞는 JSON 객체를 받는다. attachment는 {"mime", "data"(bytes)} 형태의 이미지·PDF."""
    parts = []
    if attachment:
        parts.append({"inlineData": {
            "mimeType": attachment["mime"],
            "data": base64.b64encode(attachment["data"]).decode("ascii"),
        }})
    parts.append({"text": prompt})
    body = {
        "contents": [{"parts": parts}],
        "generationConfig": {"responseMimeType": "application/json", "responseSchema": schema},
    }
    payload = post_gemini(body, retries=retries)
    try:
        return json.loads(payload["candidates"][0]["content"]["parts"][0]["text"])
    except (KeyError, IndexError, ValueError):
        raise AIUnavailable("AI 응답 형식이 올바르지 않습니다.")
