from datetime import date, timedelta

import pytest

from ai import menu as menu_module
from ai.client import AIUnavailable
from ai.menu import normalize_menus
from ai.tools import execute_tool
from db import db, today_kst
from models import Exercise, Ingredient, Meal, MealIngredient
from services.diet import expiry_label, parse_ingredient_form, parse_meal_form
from services.exercise import parse_exercise_form, trend, week_start, week_summary

MON = date(2026, 9, 7)  # 월요일


def add_ingredient(client, **overrides):
    payload = {"name": "계란", "quantity": 10, "unit": "개", "expires_on": None}
    payload.update(overrides)
    res = client.post("/api/ingredients", json=payload)
    assert res.status_code == 201, res.get_json()
    return res.get_json()


def add_exercise(client, **overrides):
    payload = {"date": "2026-09-07", "name": "스쿼트", "kind": "근력", "minutes": 30}
    payload.update(overrides)
    res = client.post("/api/exercises", json=payload)
    assert res.status_code == 201, res.get_json()
    return res.get_json()


# ----- 재료 -----

def test_ingredient_validation():
    with pytest.raises(ValueError):
        parse_ingredient_form({"name": " ", "quantity": 1})
    with pytest.raises(ValueError):
        parse_ingredient_form({"name": "두부", "quantity": 0})
    with pytest.raises(ValueError):
        parse_ingredient_form({"name": "두부", "quantity": 1, "expires_on": "내일"})
    values = parse_ingredient_form({"name": "두부", "quantity": "1", "unit": "", "expires_on": "2026-09-08"})
    assert values["unit"] == "개"
    assert values["expires_on"] == date(2026, 9, 8)


def test_expiry_labels(app):
    today = date(2026, 9, 7)
    assert expiry_label(Ingredient(name="a", quantity=1, expires_on=None), today) is None
    assert expiry_label(Ingredient(name="a", quantity=1, expires_on=today), today) == "오늘까지"
    assert expiry_label(Ingredient(name="a", quantity=1, expires_on=today + timedelta(days=3)), today) == "D-3"
    assert expiry_label(Ingredient(name="a", quantity=1, expires_on=today - timedelta(days=1)), today) == "유통기한 지남"


def test_ingredient_crud_and_sorted_by_expiry(client):
    late = add_ingredient(client, name="양파", expires_on="2026-12-30")
    soon = add_ingredient(client, name="두부", expires_on="2026-12-05")
    none = add_ingredient(client, name="소금", expires_on=None)

    names = [item["name"] for item in client.get("/api/ingredients").get_json()]
    assert names == ["두부", "양파", "소금"]

    updated = client.put(f"/api/ingredients/{late['id']}", json={"name": "양파", "quantity": 2, "unit": "개"})
    assert updated.get_json()["quantity"] == 2

    assert client.delete(f"/api/ingredients/{soon['id']}").status_code == 204
    assert client.delete(f"/api/ingredients/{none['id']}").status_code == 204


def test_deleting_ingredient_unlinks_meals(app, client):
    ingredient = add_ingredient(client, name="계란")
    res = client.post("/api/meals", json={
        "date": "2026-09-07", "meal_type": "아침", "menu": "계란말이", "ingredients": [ingredient["id"]],
    })
    assert res.status_code == 201
    assert res.get_json()["ingredients"] == [ingredient["id"]]

    client.delete(f"/api/ingredients/{ingredient['id']}")
    with app.app_context():
        assert MealIngredient.query.count() == 0
        assert Meal.query.count() == 1


# ----- 식사 -----

def test_meal_validation_and_unknown_ingredient(client):
    with pytest.raises(ValueError):
        parse_meal_form({"date": "2026-09-07", "meal_type": "야식", "menu": "라면"})
    with pytest.raises(ValueError):
        parse_meal_form({"date": "2026-09-07", "meal_type": "점심", "menu": " "})

    res = client.post("/api/meals", json={
        "date": "2026-09-07", "meal_type": "점심", "menu": "라면", "ingredients": [9999],
    })
    assert res.status_code == 400


def test_meals_list_by_date_range(client):
    client.post("/api/meals", json={"date": "2026-09-07", "meal_type": "점심", "menu": "학식", "eating_out": True})
    client.post("/api/meals", json={"date": "2026-08-01", "meal_type": "저녁", "menu": "밖의 기록"})

    rows = client.get("/api/meals?start=2026-09-01&end=2026-09-30").get_json()
    assert [row["menu"] for row in rows] == ["학식"]
    assert rows[0]["eating_out"] is True


def test_meal_bad_date_param_returns_400(client):
    assert client.get("/api/meals?start=어제").status_code == 400


# ----- 운동 -----

def test_exercise_validation_by_field():
    with pytest.raises(ValueError):
        parse_exercise_form({"date": "2026-09-07", "name": "스쿼트", "kind": "근력", "minutes": 0})
    with pytest.raises(ValueError):
        parse_exercise_form({"date": "2026-09-07", "name": "스쿼트", "kind": "수영", "minutes": 30})
    with pytest.raises(ValueError):
        parse_exercise_form({"date": "2026-09-07", "name": "러닝", "kind": "유산소", "minutes": 20, "distance_km": "많이"})

    ok = parse_exercise_form({"date": "2026-09-07", "name": "러닝", "kind": "유산소", "minutes": "25",
                              "distance_km": "3.5"})
    assert ok["minutes"] == 25
    assert ok["distance_km"] == 3.5
    assert ok["sets"] is None


def test_week_start_is_monday():
    assert week_start(MON + timedelta(days=5)) == MON
    assert week_start(MON) == MON


def test_week_summary_counts_by_day_and_kind(app, client):
    add_exercise(client, date="2026-09-07", minutes=30, kind="근력")
    add_exercise(client, date="2026-09-09", name="러닝", kind="유산소", minutes=25, distance_km=3)
    add_exercise(client, date="2026-09-13", name="요가", kind="기타", minutes=20)
    add_exercise(client, date="2026-09-14", name="다음주", kind="기타", minutes=99)

    with app.app_context():
        summary = week_summary(MON + timedelta(days=2))

    assert summary["sessions"] == 3
    assert summary["total_minutes"] == 75
    assert summary["by_day"] == [30, 0, 25, 0, 0, 0, 20]  # 월~일, 9/13은 일요일
    assert summary["by_kind"] == {"근력": 30, "유산소": 25, "기타": 20}


def test_trend_groups_by_name_and_week(app, client):
    add_exercise(client, date="2026-09-07", name="러닝", kind="유산소", minutes=20)
    add_exercise(client, date="2026-09-08", name="러닝", kind="유산소", minutes=30)
    add_exercise(client, date="2026-08-31", name="러닝", kind="유산소", minutes=10)

    with app.app_context():
        data = trend(MON, weeks=3)

    assert data["labels"] == ["08/24", "08/31", "09/07"]
    assert data["series"] == [{"name": "러닝", "minutes": [0, 10, 50]}]


def test_exercise_list_and_delete(client):
    row = add_exercise(client, date="2026-09-07")
    add_exercise(client, date="2026-09-20")
    rows = client.get("/api/exercises?week=2026-09-09").get_json()
    assert [r["date"] for r in rows] == ["2026-09-07"]
    assert client.delete(f"/api/exercises/{row['id']}").status_code == 204


# ----- AI 메뉴 추천 -----

def test_menu_normalization_drops_unknown_ingredients():
    raw = {"menus": [
        {"name": "계란밥", "uses": ["계란", "소금"], "missing": ["간장"], "note": "간단"},
        {"name": " ", "uses": [], "missing": []},
    ]}
    result = normalize_menus(raw, ["계란"])
    assert result["menus"] == [{"name": "계란밥", "uses": ["계란"], "expiring_used": [], "missing": ["간장"], "note": "간단"}]
    assert "참고용" in result["disclaimer"]


def test_menu_endpoint_without_key_returns_503(client):
    add_ingredient(client)
    assert client.post("/api/ai/menu").status_code == 503


def test_menu_endpoint_requires_ingredients(client, monkeypatch):
    monkeypatch.setenv("GOOGLE_API_KEY", "test-key")
    assert client.post("/api/ai/menu").status_code == 400


def test_menu_endpoint_with_fake_model(client, monkeypatch):
    monkeypatch.setenv("GOOGLE_API_KEY", "test-key")
    add_ingredient(client, name="계란")
    monkeypatch.setattr(menu_module, "generate_json", lambda prompt, schema: {
        "menus": [{"name": "계란말이", "uses": ["계란"], "missing": [], "note": "약불에서"}],
    })
    body = client.post("/api/ai/menu").get_json()
    assert body["menus"][0]["name"] == "계란말이"


def test_exercise_comment_fallback_without_key(client):
    add_exercise(client)
    body = client.post("/api/ai/exercise-summary", json={"week": "2026-09-07"}).get_json()
    assert body["summary"]["sessions"] == 1
    assert body["comment"] is None


def test_exercise_comment_when_ai_fails(client, monkeypatch):
    from ai import exercise_comment as comment_module

    monkeypatch.setenv("GOOGLE_API_KEY", "test-key")

    def down(prompt, schema):
        raise AIUnavailable("down")

    monkeypatch.setattr(comment_module, "generate_json", down)
    body = client.post("/api/ai/exercise-summary", json={"week": "2026-09-07"}).get_json()
    assert body["comment"] is None


# ----- AI 도구 -----

def test_agent_tools_read_diet_and_exercise(app, client):
    add_ingredient(client, name="두부", expires_on=today_kst().isoformat())
    add_exercise(client, date=today_kst().isoformat(), minutes=45)

    with app.app_context():
        result, source, proposal = execute_tool("get_ingredients", {}, today_kst())
        summary_result, _, _ = execute_tool("get_exercise_summary", {}, today_kst())

    assert result["ingredients"][0]["name"] == "두부"
    assert result["ingredients"][0]["expiry_status"] == "오늘까지"
    assert source == "냉장고 재료"
    assert proposal is None
    assert summary_result["summary"]["total_minutes"] == 45


# ----- 화면과 샘플 -----

def test_pages_render(client):
    assert client.get("/diet").status_code == 200
    assert client.get("/exercise").status_code == 200
    assert client.get("/exercise?week=not-a-date").status_code == 200


def test_sample_data_loads_and_reset_clears(app, client):
    client.post("/settings/sample")
    with app.app_context():
        assert Ingredient.query.count() == 5
        assert Meal.query.count() == 4
        assert Exercise.query.count() == 5
        assert MealIngredient.query.count() >= 1
    page = client.get("/diet").get_data(as_text=True)
    assert "두부 김치찌개" in page

    client.post("/settings/reset")
    with app.app_context():
        assert Ingredient.query.count() == 0
        assert Meal.query.count() == 0
        assert Exercise.query.count() == 0
        assert MealIngredient.query.count() == 0


def test_dashboard_shows_diet_and_exercise_cards(client):
    client.post("/settings/sample")
    page = client.get("/dashboard").get_data(as_text=True)
    assert "오늘 식단" in page
    assert "오늘 운동" in page
    assert "유통기한 임박" in page
