import os

from dotenv import load_dotenv
from flask import Flask

from ai.agent import CHAT_SUGGESTIONS
from ai.client import ai_enabled
from auth import login_required_guard
from db import db
from routes.api import api_bp
from routes.auth import auth_bp
from routes.pages import pages_bp

load_dotenv()


def create_app(test_config=None):
    app = Flask(__name__, instance_relative_config=True)
    if not os.environ.get("DATABASE_URL"):
        # 로컬 SQLite 사용 시에만 instance 폴더 생성 (Vercel은 읽기 전용 파일 시스템)
        os.makedirs(app.instance_path, exist_ok=True)

    app.config.from_mapping(
        SECRET_KEY=os.environ.get("SECRET_KEY", "dev-only-change-me"),
        SQLALCHEMY_DATABASE_URI=_database_uri(app.instance_path),
        SQLALCHEMY_TRACK_MODIFICATIONS=False,
        SESSION_COOKIE_HTTPONLY=True,
        SESSION_COOKIE_SAMESITE="Lax",
        SESSION_COOKIE_SECURE=bool(os.environ.get("DATABASE_URL")),  # 운영(HTTPS)에서만 Secure
        PERMANENT_SESSION_LIFETIME=60 * 60 * 24 * 14,  # 14일
    )
    if test_config:
        app.config.update(test_config)

    db.init_app(app)
    app.register_blueprint(auth_bp)
    app.register_blueprint(pages_bp)
    app.register_blueprint(api_bp, url_prefix="/api")
    app.before_request(login_required_guard)

    @app.context_processor
    def inject_chat_globals():
        return {"chat_suggestions": CHAT_SUGGESTIONS, "ai_on": ai_enabled()}

    with app.app_context():
        db.create_all()
        _add_missing_columns()

    return app


def _database_uri(instance_path):
    """DATABASE_URL이 있으면 사용 (Vercel Postgres/Neon은 postgres:// 형식을 줄 수 있어 보정), 없으면 로컬 SQLite."""
    url = os.environ.get("DATABASE_URL", "").strip()
    if url:
        if url.startswith("postgres://"):
            url = "postgresql://" + url[len("postgres://"):]
        if url.startswith("postgresql://"):
            # requirements의 psycopg2 드라이버를 명시 (기본값은 psycopg v3)
            url = "postgresql+psycopg2://" + url[len("postgresql://"):]
        return url
    return "sqlite:///" + os.path.join(instance_path, "maker.db")


def _add_missing_columns():
    """create_all은 기존 테이블에 새 컬럼을 넣지 않는다. 빠진 컬럼만 추가한다 (데이터는 그대로 둔다)."""
    from sqlalchemy import inspect, text

    columns = {column["name"] for column in inspect(db.engine).get_columns("user_setting")}
    if "weekly_exercise_goal" not in columns:
        with db.engine.begin() as connection:
            connection.execute(text(
                "ALTER TABLE user_setting ADD COLUMN weekly_exercise_goal INTEGER NOT NULL DEFAULT 3"
            ))


# Vercel은 모듈 수준의 `app` 변수를 찾아 실행한다.
app = create_app()

if __name__ == "__main__":
    app.run(debug=True)
