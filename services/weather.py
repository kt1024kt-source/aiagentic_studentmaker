import json
import time
import urllib.error
import urllib.parse
import urllib.request

API_URL = "https://api.open-meteo.com/v1/forecast"
# 부산대학교 부근 좌표 (금정구). 위치 정보는 서버 설정으로만 쓰고 사용자 정보는 보내지 않는다.
LATITUDE = 35.23
LONGITUDE = 129.08
PLACE = "부산대 부근"
CACHE_SECONDS = 30 * 60
TIMEOUT_SECONDS = 5

# WMO 날씨 코드 → 한국어 (Open-Meteo 기준)
WEATHER_TEXT = {
    0: "맑음", 1: "대체로 맑음", 2: "구름 조금", 3: "흐림",
    45: "안개", 48: "안개",
    51: "이슬비", 53: "이슬비", 55: "이슬비",
    61: "비", 63: "비", 65: "강한 비",
    71: "눈", 73: "눈", 75: "강한 눈",
    80: "소나기", 81: "소나기", 82: "강한 소나기",
    95: "뇌우", 96: "뇌우", 99: "뇌우",
}

_cache = {"at": 0.0, "data": None}


def current_weather():
    """현재 기온과 날씨. 실패하면 None. 성공한 결과만 30분 동안 저장한다."""
    if _cache["data"] and time.time() - _cache["at"] < CACHE_SECONDS:
        return _cache["data"]

    query = urllib.parse.urlencode({
        "latitude": LATITUDE,
        "longitude": LONGITUDE,
        "current": "temperature_2m,weather_code",
        "timezone": "Asia/Seoul",
    })
    try:
        with urllib.request.urlopen(f"{API_URL}?{query}", timeout=TIMEOUT_SECONDS) as response:
            payload = json.load(response)
        current = payload["current"]
        code = int(current["weather_code"])
        data = {
            "place": PLACE,
            "temperature": round(float(current["temperature_2m"])),
            "code": code,
            "description": WEATHER_TEXT.get(code, "날씨"),
        }
    except (urllib.error.URLError, TimeoutError, ValueError, KeyError, TypeError):
        return None

    _cache.update(at=time.time(), data=data)
    return data
