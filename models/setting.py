from datetime import date

from db import db, now_kst


class UserSetting(db.Model):
    """1인 사용이라 설정은 1행만 둔다."""

    __tablename__ = "user_setting"

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(50), nullable=False, default="")
    major = db.Column(db.String(100), nullable=False, default="")
    sleep_start = db.Column(db.String(5), nullable=False, default="23:00")
    sleep_end = db.Column(db.String(5), nullable=False, default="07:00")
    max_work_minutes = db.Column(db.Integer, nullable=False, default=240)
    preferred_time = db.Column(db.String(10), nullable=False, default="")
    monthly_budget = db.Column(db.Integer, nullable=False, default=0)
    weekly_exercise_goal = db.Column(db.Integer, nullable=False, default=3)
    semester_start = db.Column(db.Date, nullable=False, default=date(2026, 9, 1))
    semester_end = db.Column(db.Date, nullable=False, default=date(2026, 12, 18))
    created_at = db.Column(db.DateTime, nullable=False, default=now_kst)
    updated_at = db.Column(db.DateTime, nullable=False, default=now_kst, onupdate=now_kst)

    @classmethod
    def get(cls):
        setting = cls.query.first()
        if setting is None:
            setting = cls()
            db.session.add(setting)
            db.session.commit()
        return setting
