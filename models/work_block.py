from db import db, now_kst


class WorkBlock(db.Model):
    """과제 작업을 위해 캘린더에 잡아 둔 시간 블록."""

    __tablename__ = "work_block"

    id = db.Column(db.Integer, primary_key=True)
    assignment_id = db.Column(db.Integer, db.ForeignKey("assignment.id"), nullable=False)
    task_id = db.Column(db.Integer, db.ForeignKey("assignment_task.id"))
    start_at = db.Column(db.DateTime, nullable=False)
    end_at = db.Column(db.DateTime, nullable=False)
    source = db.Column(db.String(5), nullable=False, default="AI")
    done = db.Column(db.Boolean, nullable=False, default=False)
    created_at = db.Column(db.DateTime, nullable=False, default=now_kst)
    updated_at = db.Column(db.DateTime, nullable=False, default=now_kst, onupdate=now_kst)
