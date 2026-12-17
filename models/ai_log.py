from db import db, now_kst


class AILog(db.Model):
    """AI 요청과 결과, 승인 여부 기록. AI TODAY 하루 1회 캐시로도 쓴다."""

    __tablename__ = "ai_log"

    id = db.Column(db.Integer, primary_key=True)
    request_type = db.Column(db.String(20), nullable=False)
    input_summary = db.Column(db.Text, nullable=False, default="")
    result = db.Column(db.Text, nullable=False, default="")
    approved = db.Column(db.Boolean)
    created_at = db.Column(db.DateTime, nullable=False, default=now_kst)
