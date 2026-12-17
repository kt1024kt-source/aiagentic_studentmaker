from datetime import date, datetime

import pytest

from db import db
from models import Assignment
from services.assignments import d_day_label, parse_assignment_form


def create_assignment(client, due_date="2026-09-10", title="장서평가 보고서", priority="상"):
    res = client.post(
        "/assignments/new",
        data={
            "title": title,
            "subject": "교양 글쓰기",
            "due_date": due_date,
            "due_time": "18:00",
            "priority": priority,
            "description": "",
        },
    )
    assert res.status_code == 302
    return int(res.headers["Location"].rstrip("/").split("/")[-1])


def add_task(client, assignment_id, title, minutes=60):
    res = client.post(
        f"/api/assignments/{assignment_id}/tasks",
        json={"title": title, "estimated_minutes": minutes},
    )
    assert res.status_code == 201
    return res.get_json()["id"]


def test_d_day_label():
    today = date(2026, 9, 7)
    assert d_day_label(datetime(2026, 9, 10, 18, 0), today) == "D-3"
    assert d_day_label(datetime(2026, 9, 7, 23, 59), today) == "D-day"
    assert d_day_label(datetime(2026, 9, 5, 18, 0), today) == "마감 2일 지남"


def test_parse_assignment_form_requires_title_and_valid_priority():
    with pytest.raises(ValueError):
        parse_assignment_form({"title": " ", "due_date": "2026-09-10", "due_time": "18:00"})
    with pytest.raises(ValueError):
        parse_assignment_form({"title": "x", "due_date": "2026-09-10", "due_time": "18:00", "priority": "최상"})


def test_create_assignment_and_show_detail(client):
    assignment_id = create_assignment(client)

    page = client.get(f"/assignments/{assignment_id}").get_data(as_text=True)
    assert "장서평가 보고서" in page
    assert "2026-09-10 18:00" in page


def test_invalid_form_rerenders_with_error(client):
    res = client.post("/assignments/new", data={"title": "", "due_date": "2026-09-10", "due_time": "18:00"})
    assert res.status_code == 200
    assert "과제명을 입력해 주세요." in res.get_data(as_text=True)


def test_toggling_tasks_updates_progress(app, client):
    assignment_id = create_assignment(client)
    first = add_task(client, assignment_id, "자료 조사")
    add_task(client, assignment_id, "초안 작성")

    client.put(f"/api/tasks/{first}", json={"done": True})

    with app.app_context():
        assignment = db.session.get(Assignment, assignment_id)
        assert assignment.progress == 50
        assert assignment.status == "진행 중"


def test_completing_all_tasks_marks_assignment_done(app, client):
    assignment_id = create_assignment(client)
    task_id = add_task(client, assignment_id, "제출")

    client.put(f"/api/tasks/{task_id}", json={"done": True})

    with app.app_context():
        assignment = db.session.get(Assignment, assignment_id)
        assert assignment.progress == 100
        assert assignment.status == "완료"

    done_list = client.get("/assignments?status=done").get_data(as_text=True)
    assert "장서평가 보고서" in done_list


def test_task_fields_update_and_validation(client):
    assignment_id = create_assignment(client)
    task_id = add_task(client, assignment_id, "자료 조사", minutes=60)

    res = client.put(f"/api/tasks/{task_id}", json={"estimated_minutes": 120})
    assert res.get_json()["estimated_minutes"] == 120

    res = client.put(f"/api/tasks/{task_id}", json={"estimated_minutes": 99999})
    assert res.status_code == 400


def test_reorder_tasks(client):
    assignment_id = create_assignment(client)
    a = add_task(client, assignment_id, "A")
    b = add_task(client, assignment_id, "B")
    c = add_task(client, assignment_id, "C")

    res = client.put(f"/api/assignments/{assignment_id}/tasks/order", json={"ids": [c, a, b]})

    assert [t["title"] for t in res.get_json()] == ["C", "A", "B"]


def test_reorder_rejects_foreign_ids(client):
    assignment_id = create_assignment(client)
    add_task(client, assignment_id, "A")

    res = client.put(f"/api/assignments/{assignment_id}/tasks/order", json={"ids": [999]})
    assert res.status_code == 400


def test_due_date_shows_on_calendar(client):
    create_assignment(client, due_date="2026-09-10", title="보고서")

    events = client.get("/api/events?start=2026-09-10&end=2026-09-11").get_json()
    due = [e for e in events if e["kind"] == "assignment"]

    assert len(due) == 1
    assert due[0]["title"] == "마감 · 보고서"
    assert due[0]["end"] == "2026-09-10T18:00"


def test_delete_assignment_removes_tasks(app, client):
    assignment_id = create_assignment(client)
    add_task(client, assignment_id, "A")

    client.post(f"/assignments/{assignment_id}/delete")

    with app.app_context():
        from models import AssignmentTask

        assert db.session.get(Assignment, assignment_id) is None
        assert AssignmentTask.query.count() == 0


def test_dashboard_shows_progress_and_empty_states(client):
    assert "진행 중인 과제가 없습니다" in client.get("/dashboard").get_data(as_text=True)

    assignment_id = create_assignment(client, due_date="2026-12-06")
    add_task(client, assignment_id, "A")
    add_task(client, assignment_id, "B")

    page = client.get("/dashboard").get_data(as_text=True)
    assert "장서평가 보고서" in page
    assert "0%" in page


def test_sample_data_contains_assignments(client):
    client.post("/settings/sample")

    page = client.get("/assignments").get_data(as_text=True)
    assert "장서평가 보고서" in page
    assert "과제 2: 연결 리스트" in page
