from db import db, now_kst

PRIORITIES = ["상", "중", "하"]


class Assignment(db.Model):
    __tablename__ = "assignment"

    id = db.Column(db.Integer, primary_key=True)
    subject = db.Column(db.String(50), nullable=False, default="")
    title = db.Column(db.String(100), nullable=False)
    description = db.Column(db.Text, nullable=False, default="")
    due_at = db.Column(db.DateTime, nullable=False)
    priority = db.Column(db.String(2), nullable=False, default="중")
    ai_generated = db.Column(db.Boolean, nullable=False, default=False)
    source_text = db.Column(db.Text, nullable=False, default="")
    created_at = db.Column(db.DateTime, nullable=False, default=now_kst)
    updated_at = db.Column(db.DateTime, nullable=False, default=now_kst, onupdate=now_kst)

    tasks = db.relationship(
        "AssignmentTask",
        backref="assignment",
        cascade="all, delete-orphan",
        order_by="AssignmentTask.position",
    )
    work_blocks = db.relationship(
        "WorkBlock",
        cascade="all, delete-orphan",
        order_by="WorkBlock.start_at",
    )

    @property
    def total_tasks(self):
        return len(self.tasks)

    @property
    def done_tasks(self):
        return sum(1 for task in self.tasks if task.done)

    @property
    def progress(self):
        if not self.total_tasks:
            return 0
        return round(self.done_tasks * 100 / self.total_tasks)

    @property
    def is_done(self):
        return self.total_tasks > 0 and self.done_tasks == self.total_tasks

    @property
    def status(self):
        return "완료" if self.is_done else "진행 중"


class AssignmentTask(db.Model):
    __tablename__ = "assignment_task"

    id = db.Column(db.Integer, primary_key=True)
    assignment_id = db.Column(db.Integer, db.ForeignKey("assignment.id"), nullable=False)
    title = db.Column(db.String(100), nullable=False)
    position = db.Column(db.Integer, nullable=False, default=0)
    estimated_minutes = db.Column(db.Integer, nullable=False, default=60)
    done = db.Column(db.Boolean, nullable=False, default=False)
    created_at = db.Column(db.DateTime, nullable=False, default=now_kst)
    updated_at = db.Column(db.DateTime, nullable=False, default=now_kst, onupdate=now_kst)

    def to_dict(self):
        return {
            "id": self.id,
            "title": self.title,
            "position": self.position,
            "estimated_minutes": self.estimated_minutes,
            "done": self.done,
        }
