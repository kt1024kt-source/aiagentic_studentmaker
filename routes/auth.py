from urllib.parse import urlparse

from flask import Blueprint, redirect, render_template, request, session, url_for

from auth import SESSION_KEY, check_password, is_logged_in, password_protection_on

auth_bp = Blueprint("auth", __name__)


def _safe_next(target: str) -> str:
    """같은 사이트의 상대 경로만 허용한다 (외부 주소로 보내는 것을 막음)."""
    if not target or not target.startswith("/") or target.startswith("//"):
        return url_for("pages.dashboard")
    if urlparse(target).netloc:
        return url_for("pages.dashboard")
    return target


@auth_bp.route("/login", methods=["GET", "POST"])
def login():
    if not password_protection_on():
        return redirect(url_for("pages.dashboard"))

    next_url = _safe_next(request.values.get("next", ""))

    if request.method == "POST":
        if check_password(request.form.get("password", "")):
            session.clear()
            session[SESSION_KEY] = True
            session.permanent = True
            return redirect(next_url)
        return render_template("login.html", next=next_url, error="비밀번호가 올바르지 않습니다."), 401

    if is_logged_in():
        return redirect(next_url)
    return render_template("login.html", next=next_url, error=None)


@auth_bp.route("/logout", methods=["GET", "POST"])
def logout():
    session.clear()
    return redirect(url_for("auth.login"))
