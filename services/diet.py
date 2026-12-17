from datetime import date

from models import MEAL_TYPES, Ingredient, Meal, MealIngredient

EXPIRY_WARN_DAYS = 3
MAX_QUANTITY = 10000


def parse_ingredient_form(data):
    if not isinstance(data, dict):
        raise ValueError("요청 본문이 올바르지 않습니다.")

    name = str(data.get("name") or "").strip()[:50]
    if not name:
        raise ValueError("재료 이름을 입력해 주세요.")

    try:
        quantity = float(data.get("quantity", 1))
    except (TypeError, ValueError):
        raise ValueError("수량은 숫자로 입력해 주세요.")
    if quantity <= 0 or quantity > MAX_QUANTITY:
        raise ValueError(f"수량은 0보다 크고 {MAX_QUANTITY:,} 이하여야 합니다.")

    expires_on = None
    if data.get("expires_on"):
        try:
            expires_on = date.fromisoformat(data["expires_on"])
        except (TypeError, ValueError):
            raise ValueError("유통기한 날짜 형식이 올바르지 않습니다.")

    return {
        "name": name,
        "quantity": quantity,
        "unit": str(data.get("unit") or "개").strip()[:10] or "개",
        "expires_on": expires_on,
    }


def expiry_days(ingredient, today):
    if ingredient.expires_on is None:
        return None
    return (ingredient.expires_on - today).days


def expiry_label(ingredient, today):
    days = expiry_days(ingredient, today)
    if days is None:
        return None
    if days < 0:
        return "유통기한 지남"
    if days == 0:
        return "오늘까지"
    return f"D-{days}"


def sorted_ingredients():
    """유통기한이 가까운 재료를 먼저, 기한이 없는 재료는 뒤로."""
    return sorted(
        Ingredient.query.all(),
        key=lambda item: (item.expires_on is None, item.expires_on or date.max, item.name),
    )


def expiring_ingredients(today, days=EXPIRY_WARN_DAYS):
    """이미 지났거나 days일 안에 지나는 재료."""
    return [
        item for item in sorted_ingredients()
        if expiry_days(item, today) is not None and expiry_days(item, today) <= days
    ]


def parse_meal_form(data):
    if not isinstance(data, dict):
        raise ValueError("요청 본문이 올바르지 않습니다.")

    try:
        meal_date = date.fromisoformat(data.get("date") or "")
    except ValueError:
        raise ValueError("날짜 형식이 올바르지 않습니다.")

    meal_type = data.get("meal_type") or "점심"
    if meal_type not in MEAL_TYPES:
        raise ValueError("식사 유형이 올바르지 않습니다.")

    menu = str(data.get("menu") or "").strip()[:100]
    if not menu:
        raise ValueError("메뉴를 입력해 주세요.")

    try:
        ingredient_ids = sorted({int(item) for item in data.get("ingredients") or []})
    except (TypeError, ValueError):
        raise ValueError("재료 선택이 올바르지 않습니다.")

    return {
        "date": meal_date,
        "meal_type": meal_type,
        "menu": menu,
        "eating_out": bool(data.get("eating_out")),
        "ingredient_ids": ingredient_ids,
    }


def create_meal(values):
    if values["ingredient_ids"]:
        found = Ingredient.query.filter(Ingredient.id.in_(values["ingredient_ids"])).count()
        if found != len(values["ingredient_ids"]):
            raise ValueError("존재하지 않는 재료가 포함되어 있습니다.")

    meal = Meal(
        date=values["date"],
        meal_type=values["meal_type"],
        menu=values["menu"],
        eating_out=values["eating_out"],
    )
    meal.links = [MealIngredient(ingredient_id=item, amount=1) for item in values["ingredient_ids"]]
    return meal


def meals_between(start, end):
    return (
        Meal.query.filter(Meal.date >= start, Meal.date <= end)
        .order_by(Meal.date.desc(), Meal.id)
        .all()
    )
