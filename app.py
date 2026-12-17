import os

from dotenv import load_dotenv
from flask import Flask

from ai.agent import CHAT_SUGGESTIONS
from ai.client import ai_enabled
from db import db
from routes.api import api_bp
from routes.pages import pages_bp

load_dotenv()


def create_app(test_config=None):
    app = Flask(__name__, instance_relative_config=True)
    os.makedirs(app.instance_path, exist_ok=True)

    app.config.from_mapping(
        SECRET_KEY=os.environ.get("SECRET_KEY", "dev-only-change-me"),
        SQLALCHEMY_DATABASE_URI=os.environ.get("DATABASE_URL")
        or "sqlite:///" + os.path.join(app.instance_path, "maker.db"),
        SQLALCHEMY_TRACK_MODIFICATIONS=False,
    )
    if test_config:
        app.config.update(test_config)

    db.init_app(app)
    app.register_blueprint(pages_bp)
    app.register_blueprint(api_bp, url_prefix="/api")

    @app.context_processor
    def inject_chat_globals():
        return {"chat_suggestions": CHAT_SUGGESTIONS, "ai_on": ai_enabled()}

    with app.app_context():
        db.create_all()
        _add_missing_columns()

    return app


def _add_missing_columns():
    """create_all은 기존 테이블에 새 컬럼을 넣지 않는다. 빠진 컬럼만 추가한다 (데이터는 그대로 둔다)."""
    from sqlalchemy import inspect, text

    columns = {column["name"] for column in inspect(db.engine).get_columns("user_setting")}
    if "weekly_exercise_goal" not in columns:
        with db.engine.begin() as connection:
            connection.execute(text(
                "ALTER TABLE user_setting ADD COLUMN weekly_exercise_goal INTEGER NOT NULL DEFAULT 3"
            ))


if __name__ == "__main__":
    create_app().run(debug=True)
