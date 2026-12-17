from db import db, now_kst

FINANCE_CATEGORIES = {
    "수입": ["용돈", "아르바이트", "장학금", "기타"],
    "지출": ["식비", "교통비", "쇼핑", "문화생활", "교육", "기타"],
}


class Finance(db.Model):
    __tablename__ = "finance"

    id = db.Column(db.Integer, primary_key=True)
    date = db.Column(db.Date, nullable=False)
    type = db.Column(db.String(2), nullable=False)
    category = db.Column(db.String(10), nullable=False)
    amount = db.Column(db.Integer, nullable=False)
    memo = db.Column(db.String(200), nullable=False, default="")
    input_method = db.Column(db.String(10), nullable=False, default="직접")
    created_at = db.Column(db.DateTime, nullable=False, default=now_kst)
    updated_at = db.Column(db.DateTime, nullable=False, default=now_kst, onupdate=now_kst)

    def to_dict(self):
        return {
            "id": self.id,
            "date": self.date.isoformat(),
            "type": self.type,
            "category": self.category,
            "amount": self.amount,
            "memo": self.memo,
        }
