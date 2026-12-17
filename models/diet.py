from db import db, now_kst

MEAL_TYPES = ["아침", "점심", "저녁", "간식"]


class Ingredient(db.Model):
    """냉장고 재료."""

    __tablename__ = "ingredient"

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(50), nullable=False)
    quantity = db.Column(db.Float, nullable=False, default=1)
    unit = db.Column(db.String(10), nullable=False, default="개")
    expires_on = db.Column(db.Date)
    created_at = db.Column(db.DateTime, nullable=False, default=now_kst)
    updated_at = db.Column(db.DateTime, nullable=False, default=now_kst, onupdate=now_kst)

    def to_dict(self):
        return {
            "id": self.id,
            "name": self.name,
            "quantity": self.quantity,
            "unit": self.unit,
            "expires_on": self.expires_on.isoformat() if self.expires_on else None,
        }


class Meal(db.Model):
    """식사 기록. 재료 연결은 MealIngredient로 한다."""

    __tablename__ = "meal"

    id = db.Column(db.Integer, primary_key=True)
    date = db.Column(db.Date, nullable=False)
    meal_type = db.Column(db.String(4), nullable=False, default="점심")
    menu = db.Column(db.String(100), nullable=False)
    eating_out = db.Column(db.Boolean, nullable=False, default=False)
    created_at = db.Column(db.DateTime, nullable=False, default=now_kst)
    updated_at = db.Column(db.DateTime, nullable=False, default=now_kst, onupdate=now_kst)

    links = db.relationship("MealIngredient", cascade="all, delete-orphan", backref="meal")

    def to_dict(self):
        return {
            "id": self.id,
            "date": self.date.isoformat(),
            "meal_type": self.meal_type,
            "menu": self.menu,
            "eating_out": self.eating_out,
            "ingredients": [link.ingredient_id for link in self.links],
        }


class MealIngredient(db.Model):
    __tablename__ = "meal_ingredient"

    id = db.Column(db.Integer, primary_key=True)
    meal_id = db.Column(db.Integer, db.ForeignKey("meal.id"), nullable=False)
    ingredient_id = db.Column(db.Integer, db.ForeignKey("ingredient.id"), nullable=False)
    amount = db.Column(db.Float, nullable=False, default=1)
