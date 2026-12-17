from datetime import date, datetime, time, timedelta

import pytest

from db import db, today_kst
from models import Assignment, AssignmentTask, Schedule, UserSetting, WorkBlock
from services.free_slots import free_slot_starts, in_sleep
from services.planner import apply_plan, build_plan

NOW = datetime(2026, 9, 7, 9, 0)  # 월요일 오전 9시
DUE = datetime(2026, 9, 8, 0, 0)  # 다음 날 자정 마감


def setup_assignment(tasks, due=DUE):
    setting = UserSetting.get()
    assignment = Assignment(title="보고서", subject="교양", due_at=due, priority="중")
    assignment.tasks = [
        AssignmentTask(title=title, position=i, estimated_minutes=minutes)
        for i, (title, minutes) in enumerate(tasks)
    ]
    db.session.add(assignment)
    db.session.commit()
    return assignment, setting


def add_one_off(title, start, end):
    db.session.add(
        Schedule(title=title, start_at=start, end_at=end, type="약속", is_fixed=False,
                 repeat_weekdays="", exception_dates="", color="#000000", memo="")
    )
    db.session.commit()


def test_in_sleep_handles_midnight_crossing():
    assert in_sleep(datetime(2026, 9, 7, 2, 0), "23:00", "07:00")
    assert in_sleep(datetime(2026, 9, 7, 23, 30), "23:00", "07:00")
    assert not in_sleep(datetime(2026, 9, 7, 12, 0), "23:00", "07:00")


def test_free_slots_skip_busy_and_sleep():
    busy = [(datetime(2026, 9, 7, 10, 0), datetime(2026, 9, 7, 11, 0))]
    slots = free_slot_starts(datetime(2026, 9, 7, 9, 0), datetime(2026, 9, 7, 12, 0), busy, "23:00", "07:00")

    assert [s.strftime("%H:%M") for s in slots] == ["09:00", "09:30", "11:00", "11:30"]


def test_plan_places_tasks_in_order_around_busy_time(app):
    with app.app_context():
        add_one_off("회의", datetime(2026, 9, 7, 10, 0), datetime(2026, 9, 7, 11, 0))
        assignment, setting = setup_assignment([("자료 조사", 60), ("초안", 90)])

        plan = build_plan(assignment, setting, now=NOW)

        spans = [(b["task"].title, b["start"].strftime("%H:%M"), b["end"].strftime("%H:%M")) for b in plan["blocks"]]
        assert spans == [("자료 조사", "09:00", "10:00"), ("초안", "11:00", "12:30")]
        assert plan["shortfall"] == []


def test_daily_cap_creates_shortfall(app):
    with app.app_context():
        assignment, setting = setup_assignment([("A", 60), ("B", 90)])
        setting.max_work_minutes = 60  # 하루 2칸(60분)만 사용

        plan = build_plan(assignment, setting, now=NOW)

        assert sum(int((b["end"] - b["start"]).total_seconds() // 60) for b in plan["blocks"]) == 60
        assert plan["shortfall"] == [{"task_id": assignment.tasks[1].id, "title": "B", "minutes": 90}]
        assert any("부족" in reason for reason in plan["reasons"])


def test_preferred_time_window_is_used_first(app):
    with app.app_context():
        assignment, setting = setup_assignment([("A", 60), ("B", 90)])
        setting.preferred_time = "저녁"

        plan = build_plan(assignment, setting, now=NOW)

        assert plan["blocks"]
        for block in plan["blocks"]:
            assert 18 <= block["start"].hour and block["end"].hour <= 23


def test_done_tasks_are_skipped(app):
    with app.app_context():
        assignment, setting = setup_assignment([("A", 60), ("B", 60)])
        assignment.tasks[0].done = True
        db.session.commit()

        plan = build_plan(assignment, setting, now=NOW)

        assert [b["task"].title for b in plan["blocks"]] == ["B"]


def test_apply_rejects_overlap_with_existing_event(app):
    with app.app_context():
        add_one_off("회의", datetime(2026, 9, 7, 10, 0), datetime(2026, 9, 7, 11, 0))
        assignment, _ = setup_assignment([("A", 60)])
        task_id = assignment.tasks[0].id

        with pytest.raises(ValueError):
            apply_plan(
                assignment,
                [{"task_id": task_id, "start": datetime(2026, 9, 7, 10, 30), "end": datetime(2026, 9, 7, 11, 30)}],
                now=NOW,
            )


def test_apply_replaces_previous_ai_blocks(app):
    with app.app_context():
        assignment, _ = setup_assignment([("A", 60)])
        task_id = assignment.tasks[0].id
        first = {"task_id": task_id, "start": datetime(2026, 9, 7, 9, 0), "end": datetime(2026, 9, 7, 10, 0)}
        second = {"task_id": task_id, "start": datetime(2026, 9, 7, 12, 0), "end": datetime(2026, 9, 7, 13, 0)}

        apply_plan(assignment, [first], now=NOW)
        db.session.commit()
        apply_plan(assignment, [second], now=NOW)
        db.session.commit()

        blocks = WorkBlock.query.all()
        assert len(blocks) == 1
        assert blocks[0].start_at == second["start"]


def test_apply_rejects_block_outside_task_list_or_after_due(app):
    with app.app_context():
        assignment, _ = setup_assignment([("A", 60)])
        task_id = assignment.tasks[0].id

        with pytest.raises(ValueError):
            apply_plan(assignment, [{"task_id": 9999, "start": NOW, "end": datetime(2026, 9, 7, 10, 0)}], now=NOW)
        with pytest.raises(ValueError):
            apply_plan(assignment, [{"task_id": task_id, "start": NOW, "end": datetime(2026, 9, 8, 1, 0)}], now=NOW)


# ----- API -----

FAR_DUE = "2030-01-10T23:59"


def make_assignment_via_api(client, tasks):
    res = client.post(
        "/assignments/new",
        data={"title": "API 과제", "subject": "", "due_date": "2030-01-10", "due_time": "23:59",
              "priority": "중", "description": ""},
    )
    assignment_id = int(res.headers["Location"].rstrip("/").split("/")[-1])
    for title, minutes in tasks:
        client.post(f"/api/assignments/{assignment_id}/tasks", json={"title": title, "estimated_minutes": minutes})
    return assignment_id


def test_propose_then_apply_shows_work_blocks_on_calendar(client):
    assignment_id = make_assignment_via_api(client, [("자료 조사", 60), ("초안", 60)])

    plan = client.post(f"/api/assignments/{assignment_id}/plan").get_json()
    assert plan["blocks"], "빈 시간이 있으면 블록이 제안되어야 한다"
    assert plan["blocks"][0]["label"]

    chosen = [{"task_id": b["task_id"], "start": b["start"], "end": b["end"]} for b in plan["blocks"]]
    res = client.post(f"/api/assignments/{assignment_id}/plan/apply", json={"blocks": chosen})
    assert res.get_json()["saved"] == len(chosen)

    first_day = plan["blocks"][0]["start"][:10]
    next_day = (date.fromisoformat(first_day) + timedelta(days=1)).isoformat()
    events = client.get(f"/api/events?start={first_day}&end={next_day}").get_json()
    work = [e for e in events if e["kind"] == "work_block"]
    assert work and work[0]["className"] == "work-block"


def test_clear_work_blocks_removes_ai_blocks(client):
    assignment_id = make_assignment_via_api(client, [("A", 30)])
    plan = client.post(f"/api/assignments/{assignment_id}/plan").get_json()
    chosen = [{"task_id": b["task_id"], "start": b["start"], "end": b["end"]} for b in plan["blocks"]]
    client.post(f"/api/assignments/{assignment_id}/plan/apply", json={"blocks": chosen})

    assert client.delete(f"/api/assignments/{assignment_id}/work-blocks").status_code == 204
    with client.application.app_context():
        assert WorkBlock.query.count() == 0


def test_apply_with_bad_payload_returns_400(client):
    assignment_id = make_assignment_via_api(client, [("A", 30)])
    res = client.post(f"/api/assignments/{assignment_id}/plan/apply", json={"blocks": [{"task_id": 1}]})
    assert res.status_code == 400


def test_dashboard_shows_today_work_blocks(app, client):
    today = today_kst()
    with app.app_context():
        assignment, _ = setup_assignment([("A", 60)], due=datetime.combine(today + timedelta(days=3), time(23, 59)))
        db.session.add(WorkBlock(
            assignment_id=assignment.id,
            task_id=assignment.tasks[0].id,
            start_at=datetime.combine(today, time(9, 0)),
            end_at=datetime.combine(today, time(10, 0)),
        ))
        db.session.commit()

    page = client.get("/dashboard").get_data(as_text=True)
    assert "09:00" in page and "보고서" in page
