from db import db, now_kst

EXERCISE_KINDS = ["근력", "유산소", "기타"]


class Exercise(db.Model):
    __tablename__ = "exercise"

    id = db.Column(db.Integer, primary_key=True)
    date = db.Column(db.Date, nullable=False)
    name = db.Column(db.String(50), nullable=False)
    kind = db.Column(db.String(4), nullable=False, default="기타")
    minutes = db.Column(db.Integer, nullable=False, default=0)
    sets = db.Column(db.Integer)
    reps = db.Column(db.Integer)
    weight_kg = db.Column(db.Float)
    distance_km = db.Column(db.Float)
    memo = db.Column(db.String(200), nullable=False, default="")
    created_at = db.Column(db.DateTime, nullable=False, default=now_kst)
    updated_at = db.Column(db.DateTime, nullable=False, default=now_kst, onupdate=now_kst)

    def to_dict(self):
        return {
            "id": self.id,
            "date": self.date.isoformat(),
            "name": self.name,
            "kind": self.kind,
            "minutes": self.minutes,
            "sets": self.sets,
            "reps": self.reps,
            "weight_kg": self.weight_kg,
            "distance_km": self.distance_km,
            "memo": self.memo,
        }
