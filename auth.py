"""1인 비밀번호 보호.

- 비밀번호는 환경변수 APP_PASSWORD에만 둔다 (DB 저장 없음).
- 로그인 성공 시 세션에 표시를 남긴다. 세션은 SECRET_KEY로 서명된다.
- APP_PASSWORD가 비어 있으면 보호를 끈다 (로컬 개발·테스트용).
"""
import hmac
import os

from flask import jsonify, redirect, request, session, url_for

SESSION_KEY = "auth_ok"
PUBLIC_ENDPOINTS = {"auth.login", "auth.logout", "static"}


def password_protection_on() -> bool:
    return bool(os.environ.get("APP_PASSWORD", "").strip())


def check_password(candidate: str) -> bool:
    expected = os.environ.get("APP_PASSWORD", "").strip()
    if not expected:
        return False
    return hmac.compare_digest(candidate.encode("utf-8"), expected.encode("utf-8"))


def is_logged_in() -> bool:
    return bool(session.get(SESSION_KEY))


def login_required_guard():
    """before_request 훅. 보호 대상이 아니면 None을 반환해 통과시킨다."""
    if not password_protection_on():
        return None
    if request.endpoint in PUBLIC_ENDPOINTS or request.endpoint is None:
        return None
    if is_logged_in():
        return None
    if request.path.startswith("/api/"):
        return jsonify({"error": "로그인이 필요합니다.", "login_url": url_for("auth.login")}), 401
    return redirect(url_for("auth.login", next=request.full_path.rstrip("?")))
