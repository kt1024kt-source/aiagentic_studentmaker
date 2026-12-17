import json
from datetime import date

from ai.client import generate_json
from ai.log import write_log

MAX_MENUS = 5
MAX_NAMES = 10
DISCLAIMER = "참고용입니다. 레시피와 분량은 직접 확인하세요."

MENU_SCHEMA = {
    "type": "OBJECT",
    "properties": {
        "menus": {
            "type": "ARRAY",
            "items": {
                "type": "OBJECT",
                "properties": {
                    "name": {"type": "STRING", "description": "메뉴 이름"},
                    "uses": {"type": "ARRAY", "items": {"type": "STRING"}, "description": "목록에 있는 재료"},
                    "missing": {
                        "type": "ARRAY",
                        "items": {"type": "STRING"},
                        "description": "더 필요한 재료 (흔한 양념 제외)",
                    },
                    "note": {"type": "STRING", "description": "간단한 조리 팁 한 문장"},
                },
                "required": ["name", "uses", "missing"],
            },
        },
    },
    "required": ["menus"],
}


def build_prompt(ingredients):
    lines = [
        {
            "name": item["name"],
            "quantity": item["quantity"],
            "unit": item["unit"],
            "expires_on": item["expires_on"],
        }
        for item in ingredients
    ]
    return (
        "대학생 자취 상황입니다. 아래 냉장고 재료로 만들 수 있는 한국 가정식·간편식 메뉴를 "
        f"{MAX_MENUS}개 이내로 제안하세요.\n"
        "- uses에는 반드시 아래 목록에 있는 재료 이름만 넣으세요.\n"
        "- missing에는 추가로 사야 할 재료만 넣으세요. 기본 양념(소금, 간장, 설탕, 식용유)은 제외합니다.\n"
        "- 유통기한이 가까운 재료를 가능한 한 먼저 쓰는 메뉴를 고르세요.\n"
        "- 분량과 조리법의 정확성은 보장하지 않습니다.\n\n"
        "[재료]\n" + json.dumps(lines, ensure_ascii=False)
    )


def normalize_menus(raw, known_names, expiring_names=()):
    known = set(known_names)
    expiring = set(expiring_names)
    menus = []
    for item in (raw.get("menus") or [])[:MAX_MENUS]:
        name = str(item.get("name", "")).strip()[:60]
        if not name:
            continue
        uses = [u for u in (item.get("uses") or []) if u in known][:MAX_NAMES]
        missing = [str(m).strip()[:30] for m in (item.get("missing") or []) if str(m).strip()][:MAX_NAMES]
        menus.append({
            "name": name,
            "uses": uses,
            # 유통기한 임박 재료를 쓰는지는 AI가 아니라 코드가 판단한다
            "expiring_used": [u for u in uses if u in expiring],
            "missing": missing,
            "note": str(item.get("note", "")).strip()[:120],
        })
    # 임박 재료를 쓰는 메뉴를 앞으로
    menus.sort(key=lambda menu: not menu["expiring_used"])
    return {"menus": menus, "disclaimer": DISCLAIMER}


def expiring_names(ingredients, today, days=3):
    names = []
    for item in ingredients:
        if item["expires_on"]:
            left = (date.fromisoformat(item["expires_on"]) - today).days
            if left <= days:
                names.append(item["name"])
    return names


def recommend_menus(ingredients, today=None):
    """재료 목록 → 메뉴 제안. 저장하지 않는다. AI 키가 없으면 AIUnavailable이 올라온다."""
    today = today or date.today()
    raw = generate_json(build_prompt(ingredients), MENU_SCHEMA)
    result = normalize_menus(raw, [item["name"] for item in ingredients], expiring_names(ingredients, today))
    write_log("menu", f"재료 {len(ingredients)}개", json.dumps(result, ensure_ascii=False))
    return result
