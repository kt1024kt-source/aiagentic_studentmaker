from db import db, now_kst

SCHEDULE_TYPES = ["수업", "알바", "약속", "시험", "동아리", "기타"]
WEEKDAY_NAMES = ["월", "화", "수", "목", "금", "토", "일"]


class Schedule(db.Model):
    __tablename__ = "schedule"

    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(100), nullable=False)
    start_at = db.Column(db.DateTime, nullable=False)
    end_at = db.Column(db.DateTime, nullable=False)
    type = db.Column(db.String(10), nullable=False, default="기타")
    is_fixed = db.Column(db.Boolean, nullable=False, default=False)
    # 0=월 ... 6=일, 예: "0,2"
    repeat_weekdays = db.Column(db.String(20), nullable=False, default="")
    repeat_start = db.Column(db.Date)
    repeat_end = db.Column(db.Date)
    # 반복에서 제외할 날짜 목록, 예: "2026-09-08,2026-09-15"
    exception_dates = db.Column(db.Text, nullable=False, default="")
    color = db.Column(db.String(7), nullable=False, default="#4f7cff")
    memo = db.Column(db.Text, nullable=False, default="")
    created_at = db.Column(db.DateTime, nullable=False, default=now_kst)
    updated_at = db.Column(db.DateTime, nullable=False, default=now_kst, onupdate=now_kst)

    def weekday_list(self):
        return [int(x) for x in self.repeat_weekdays.split(",") if x]

    def exception_set(self):
        return {x for x in self.exception_dates.split(",") if x}

    def to_dict(self):
        return {
            "id": self.id,
            "title": self.title,
            "start": self.start_at.isoformat(timespec="minutes"),
            "end": self.end_at.isoformat(timespec="minutes"),
            "type": self.type,
            "is_fixed": self.is_fixed,
            "weekdays": self.weekday_list(),
            "repeat_start": self.repeat_start.isoformat() if self.repeat_start else None,
            "repeat_end": self.repeat_end.isoformat() if self.repeat_end else None,
            "exception_dates": sorted(self.exception_set()),
            "color": self.color,
            "memo": self.memo,
        }
