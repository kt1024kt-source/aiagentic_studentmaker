from db import db, now_kst


class Favorite(db.Model):
    """대시보드에 두는 즐겨찾는 웹사이트."""

    __tablename__ = "favorite"

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(20), nullable=False)
    url = db.Column(db.String(300), nullable=False)
    created_at = db.Column(db.DateTime, nullable=False, default=now_kst)

    def to_dict(self):
        return {"id": self.id, "name": self.name, "url": self.url}
