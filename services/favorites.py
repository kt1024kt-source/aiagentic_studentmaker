from urllib.parse import urlparse

from models import Favorite

MAX_FAVORITES = 20
MAX_URL_LENGTH = 300


def parse_favorite_form(data):
    if not isinstance(data, dict):
        raise ValueError("요청 본문이 올바르지 않습니다.")

    url = str(data.get("url") or "").strip()
    if not url:
        raise ValueError("주소를 입력해 주세요.")
    if "://" not in url:
        url = "https://" + url

    parsed = urlparse(url)
    try:
        parsed.port  # 잘못된 포트(예: javascript:alert(1))를 걸러낸다
    except ValueError:
        raise ValueError("주소 형식이 올바르지 않습니다.")
    if parsed.scheme not in ("http", "https") or not parsed.hostname or " " in parsed.netloc:
        raise ValueError("http 또는 https 주소만 등록할 수 있습니다.")
    if len(url) > MAX_URL_LENGTH:
        raise ValueError("주소가 너무 깁니다.")

    name = str(data.get("name") or "").strip()[:20] or parsed.hostname.removeprefix("www.")[:20]
    return {"name": name, "url": url}


def ensure_room():
    if Favorite.query.count() >= MAX_FAVORITES:
        raise ValueError(f"즐겨찾기는 최대 {MAX_FAVORITES}개까지 등록할 수 있습니다.")
