import pytest

from db import db, today_kst
from models import Finance, UserSetting
from services.finance import month_summary, parse_finance_form, parse_month, shift_month


def add(client, **overrides):
    payload = {"date": "2026-09-03", "type": "지출", "category": "식비", "amount": 10000, "memo": ""}
    payload.update(overrides)
    res = client.post("/api/finance", json=payload)
    assert res.status_code == 201, res.get_json()
    return res.get_json()


def test_form_validation():
    with pytest.raises(ValueError):
        parse_finance_form({"date": "2026-09-03", "type": "지출", "category": "월급", "amount": 1000})
    with pytest.raises(ValueError):
        parse_finance_form({"date": "2026-09-03", "type": "지출", "category": "식비", "amount": 0})
    with pytest.raises(ValueError):
        parse_finance_form({"date": "9월 3일", "type": "지출", "category": "식비", "amount": 1000})
    with pytest.raises(ValueError):
        parse_finance_form({"date": "2026-09-03", "type": "수입", "category": "식비", "amount": 1000})

    ok = parse_finance_form({"date": "2026-09-03", "type": "수입", "category": "용돈", "amount": "5000"})
    assert ok["amount"] == 5000


def test_month_helpers():
    assert shift_month(parse_month("2026-01"), -1).strftime("%Y-%m") == "2025-12"
    with pytest.raises(ValueError):
        parse_month("2026-13")


def test_monthly_summary_totals_budget_and_change(app, client):
    add(client, amount=10000, category="식비")
    add(client, amount=5000, category="교통비")
    add(client, date="2026-09-05", type="수입", category="아르바이트", amount=300000)
    add(client, date="2026-08-10", amount=20000, category="쇼핑")

    with app.app_context():
        setting = UserSetting.get()
        setting.monthly_budget = 30000
        db.session.commit()
        summary = month_summary(parse_month("2026-09"))

    assert summary["expense"] == 15000
    assert summary["income"] == 300000
    assert summary["net"] == 285000
    assert summary["budget_usage_percent"] == 50
    assert summary["previous_expense"] == 20000
    assert summary["change"] == -5000
    assert summary["by_category"][0] == {"category": "식비", "amount": 10000, "percent": 67}


def test_summary_without_budget_has_no_usage(app):
    with app.app_context():
        summary = month_summary(parse_month("2026-09"))
    assert summary["budget"] == 0
    assert summary["budget_usage_percent"] is None


def test_list_delete_and_month_filter(client):
    created = add(client, date="2026-09-03")
    add(client, date="2026-10-01")

    rows = client.get("/api/finance?month=2026-09").get_json()
    assert [r["id"] for r in rows] == [created["id"]]

    assert client.delete(f"/api/finance/{created['id']}").status_code == 204
    assert client.get("/api/finance?month=2026-09").get_json() == []


def test_invalid_month_returns_400(client):
    assert client.get("/api/finance?month=2026-13").status_code == 400


def test_finance_page_renders_with_data(client):
    add(client, memo="학식")
    page = client.get("/finance?month=2026-09").get_data(as_text=True)
    assert "2026-09 소비" in page
    assert "학식" in page


def test_sample_data_and_reset_clear_finance(app, client):
    client.post("/settings/sample")
    with app.app_context():
        assert Finance.query.count() > 0
    client.post("/settings/reset")
    with app.app_context():
        assert Finance.query.count() == 0


def test_dashboard_shows_finance_card(client):
    add(client, date=today_kst().isoformat(), amount=7000)
    page = client.get("/dashboard").get_data(as_text=True)
    assert "이번 달 지출" in page
