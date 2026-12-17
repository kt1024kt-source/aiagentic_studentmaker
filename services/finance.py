from calendar import monthrange
from datetime import date

from db import today_kst
from models import FINANCE_CATEGORIES, Finance, UserSetting

MAX_AMOUNT = 100_000_000


def parse_month(value=None):
    """'YYYY-MM' → 그 달의 1일. 없으면 이번 달."""
    if not value:
        today = today_kst()
        return date(today.year, today.month, 1)
    try:
        year, month = value.split("-")
        return date(int(year), int(month), 1)
    except (ValueError, AttributeError):
        raise ValueError("월 형식은 YYYY-MM 이어야 합니다.")


def shift_month(first, delta):
    index = first.year * 12 + (first.month - 1) + delta
    return date(index // 12, index % 12 + 1, 1)


def month_bounds(first):
    last_day = monthrange(first.year, first.month)[1]
    return first, date(first.year, first.month, last_day)


def parse_finance_form(data):
    if not isinstance(data, dict):
        raise ValueError("요청 본문이 올바르지 않습니다.")

    try:
        entry_date = date.fromisoformat(data.get("date") or "")
    except ValueError:
        raise ValueError("날짜 형식이 올바르지 않습니다.")

    entry_type = data.get("type") or "지출"
    if entry_type not in FINANCE_CATEGORIES:
        raise ValueError("유형은 수입 또는 지출이어야 합니다.")

    category = data.get("category") or FINANCE_CATEGORIES[entry_type][0]
    if category not in FINANCE_CATEGORIES[entry_type]:
        raise ValueError(f"{entry_type} 카테고리가 올바르지 않습니다.")

    try:
        amount = int(data.get("amount"))
    except (TypeError, ValueError):
        raise ValueError("금액은 숫자로 입력해 주세요.")
    if amount <= 0 or amount > MAX_AMOUNT:
        raise ValueError(f"금액은 1원 이상 {MAX_AMOUNT:,}원 이하로 입력해 주세요.")

    return {
        "date": entry_date,
        "type": entry_type,
        "category": category,
        "amount": amount,
        "memo": (data.get("memo") or "").strip()[:200],
    }


def list_transactions(first):
    start, end = month_bounds(first)
    return (
        Finance.query.filter(Finance.date >= start, Finance.date <= end)
        .order_by(Finance.date.desc(), Finance.id.desc())
        .all()
    )


def _totals(first):
    start, end = month_bounds(first)
    rows = Finance.query.filter(Finance.date >= start, Finance.date <= end).all()
    income = sum(row.amount for row in rows if row.type == "수입")
    expense = sum(row.amount for row in rows if row.type == "지출")
    by_category = {}
    for row in rows:
        if row.type == "지출":
            by_category[row.category] = by_category.get(row.category, 0) + row.amount
    return income, expense, by_category


def month_summary(first):
    income, expense, by_category = _totals(first)
    previous_first = shift_month(first, -1)
    _, previous_expense, _ = _totals(previous_first)

    budget = UserSetting.get().monthly_budget
    categories = [
        {"category": name, "amount": amount, "percent": round(amount * 100 / expense) if expense else 0}
        for name, amount in sorted(by_category.items(), key=lambda item: item[1], reverse=True)
    ]
    return {
        "month": first.strftime("%Y-%m"),
        "income": income,
        "expense": expense,
        "net": income - expense,
        "budget": budget,
        "budget_usage_percent": round(expense * 100 / budget) if budget else None,
        "by_category": categories,
        "previous_month": previous_first.strftime("%Y-%m"),
        "previous_expense": previous_expense,
        "change": expense - previous_expense,
    }


def today_totals(day):
    rows = Finance.query.filter(Finance.date == day).all()
    return {
        "income": sum(row.amount for row in rows if row.type == "수입"),
        "expense": sum(row.amount for row in rows if row.type == "지출"),
    }
