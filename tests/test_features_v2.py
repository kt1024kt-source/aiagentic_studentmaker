import io
from datetime import datetime

from ai import menu as menu_module
from db import db
from models import Exercise, Finance, Schedule, UserSetting, WorkBlock
from services.exercise import apply_exercise_plan, recommend_exercise_blocks
from services.finance_import import parse_bank_csv
from ai.menu import normalize_menus

SCHEDULE_PAYLOAD = {
    "title": "자료구조", "type": "수업", "color": "#4f7cff", "memo": "",
    "is_fixed": True, "start": "2030-01-07T10:00", "end": "2030-01-07T11:30",
    "weekdays": [0], "repeat_start": "2030-01-07", "repeat_end": "2030-01-28",
}


def create(client, **overrides):
    payload = dict(SCHEDULE_PAYLOAD)
    payload.update(overrides)
    res = client.post("/api/schedules", json=payload)
    assert res.status_code == 201, res.get_json()
    return res.get_json()


# ----- S-3 반복 일정의 제외 날짜 -----

def test_exception_dates_hide_occurrence(client):
    created = create(client, exception_dates=["2030-01-14"])
    assert created["exception_dates"] == ["2030-01-14"]

    events = client.get("/api/events?start=2030-01-14&end=2030-01-15").get_json()
    assert [e for e in events if e["kind"] == "schedule"] == []


def test_exception_dates_cleared_when_not_fixed(client):
    created = create(client, is_fixed=False, start="2030-01-07T10:00", end="2030-01-07T11:00",
                     exception_dates=["2030-01-07"])
    assert created["exception_dates"] == []


def test_exception_date_must_be_valid(client):
    res = client.post("/api/schedules", json=dict(SCHEDULE_PAYLOAD, exception_dates=["내일"]))
    assert res.status_code == 400


# ----- S-8 / AI-5 겹침 경고와 빈 시간 대안 -----

def test_conflict_is_reported_with_alternative(client):
    create(client, title="기존 수업", is_fixed=False, start="2030-02-01T10:00", end="2030-02-01T11:00",
           weekdays=[], repeat_start=None, repeat_end=None)
    created = create(client, title="새 약속", is_fixed=False, start="2030-02-01T10:30",
                     end="2030-02-01T11:30", weekdays=[], repeat_start=None, repeat_end=None)

    assert created["conflicts"][0]["title"] == "기존 수업"
    assert created["suggestion"] is not None
    assert created["suggestion"]["start"].startswith("2030-02-01T")


def test_no_conflict_means_empty_list(client):
    created = create(client, title="혼자", is_fixed=False, start="2030-03-01T10:00", end="2030-03-01T11:00",
                     weekdays=[], repeat_start=None, repeat_end=None)
    assert created["conflicts"] == []
    assert created["suggestion"] is None


def test_week_view_tab_present(client):
    page = client.get("/schedule").get_data(as_text=True)
    assert 'data-view="timeGridWeek"' in page
    assert 'id="exception-add"' in page


# ----- 작업 블록 완료 체크 -----

def test_work_block_done_toggle_updates_calendar_class(app, client):
    with app.app_context():
        from models import Assignment, AssignmentTask
        assignment = Assignment(title="블록 과제", subject="", due_at=datetime(2030, 1, 12, 23, 59), priority="중")
        assignment.tasks = [AssignmentTask(title="설계", position=0, estimated_minutes=60)]
        db.session.add(assignment)
        db.session.commit()
        block = WorkBlock(assignment_id=assignment.id, task_id=assignment.tasks[0].id,
                          start_at=datetime(2030, 1, 8, 9, 0), end_at=datetime(2030, 1, 8, 10, 0))
        db.session.add(block)
        db.session.commit()
        block_id = block.id

    res = client.patch(f"/api/work-blocks/{block_id}", json={"done": True})
    assert res.get_json() == {"id": block_id, "done": True}

    events = client.get("/api/events?start=2030-01-08&end=2030-01-09").get_json()
    work = [e for e in events if e["kind"] == "work_block"]
    assert work[0]["className"] == "work-block done"


# ----- 은행 CSV 가져오기 -----

BANK_CSV = (
    "거래일시,적요,출금액,입금액,잔액\n"
    "2026-09-03 12:10:00,스타벅스 강남점,5800,,120000\n"
    "2026-09-04,버스 환승,1500,,118500\n"
    "2026-09-05,아르바이트 입금,,240000,358500\n"
    "2026-09-06,쿠팡 주문,0,,358500\n"
).encode("utf-8")


def test_parse_bank_csv_detects_type_and_category():
    rows = parse_bank_csv(BANK_CSV.decode("utf-8"))

    assert [r["type"] for r in rows] == ["지출", "지출", "수입"]
    assert rows[0] == {"date": "2026-09-03", "type": "지출", "category": "식비",
                       "amount": 5800, "memo": "스타벅스 강남점"}
    assert rows[1]["category"] == "교통비"
    assert rows[2]["amount"] == 240000


def test_bank_csv_without_required_columns_is_rejected():
    import pytest

    with pytest.raises(ValueError):
        parse_bank_csv("이름,나이\n홍길동,20\n")


def test_import_preview_then_save(app, client):
    upload = (io.BytesIO(BANK_CSV), "bank.csv")
    res = client.post("/api/finance/import", data={"file": upload}, content_type="multipart/form-data")
    assert res.status_code == 200
    body = res.get_json()
    assert body["count"] == 3

    with app.app_context():
        assert Finance.query.count() == 0  # 미리보기는 저장하지 않는다

    res = client.post("/api/finance/import/save", json={"rows": body["rows"]})
    assert res.status_code == 201
    with app.app_context():
        assert Finance.query.count() == 3


def test_import_rejects_non_csv(client):
    res = client.post("/api/finance/import",
                      data={"file": (io.BytesIO(b"x"), "bank.xlsx")}, content_type="multipart/form-data")
    assert res.status_code == 400


# ----- 주간 운동 목표와 빈 시간 추천 -----

def test_exercise_plan_fills_remaining_goal_on_different_days(app):
    now = datetime(2030, 1, 7, 9, 0)  # 월요일 아침
    with app.app_context():
        UserSetting.get().weekly_exercise_goal = 3
        db.session.commit()
        result = recommend_exercise_blocks(now, 3)

    assert result["remaining"] == 3
    days = {block["start"][:10] for block in result["blocks"]}
    assert len(result["blocks"]) == 3
    assert len(days) == 3


def test_exercise_plan_is_empty_when_goal_reached(app, client):
    with app.app_context():
        for day in (7, 8, 9):
            db.session.add(Exercise(date=datetime(2030, 1, day).date(), name="걷기", kind="기타", minutes=20))
        db.session.commit()
        assert recommend_exercise_blocks(datetime(2030, 1, 7, 9, 0), 3)["blocks"] == []


def test_exercise_plan_apply_creates_schedule(app, client):
    res = client.post("/api/exercises/plan/apply", json={"blocks": [
        {"start": "2030-01-08T18:00", "end": "2030-01-08T19:00"},
    ]})
    assert res.status_code == 201
    with app.app_context():
        saved = Schedule.query.filter_by(title="운동 예정").all()
        assert len(saved) == 1


def test_exercise_plan_apply_rejects_overlap(app):
    with app.app_context():
        db.session.add(Schedule(title="회의", start_at=datetime(2030, 1, 8, 18, 0),
                                end_at=datetime(2030, 1, 8, 19, 0), type="약속", color="#000000"))
        db.session.commit()
        import pytest

        with pytest.raises(ValueError):
            apply_exercise_plan([{"start": datetime(2030, 1, 8, 18, 30), "end": datetime(2030, 1, 8, 19, 30)}],
                                datetime(2030, 1, 7, 9, 0))


def test_goal_setting_is_saved(app, client):
    res = client.post("/settings", data={
        "name": "", "major": "", "sleep_start": "23:00", "sleep_end": "07:00",
        "max_work_minutes": "240", "preferred_time": "", "monthly_budget": "0",
        "weekly_exercise_goal": "5", "semester_start": "2030-03-01", "semester_end": "2030-06-30",
    })
    assert res.status_code == 302
    with app.app_context():
        assert UserSetting.get().weekly_exercise_goal == 5


# ----- M-4 임박 재료, M-5 외식 연결 -----

def test_menus_using_expiring_ingredients_come_first():
    raw = {"menus": [
        {"name": "A", "uses": ["양파"], "missing": []},
        {"name": "B", "uses": ["두부"], "missing": []},
    ]}
    result = normalize_menus(raw, ["양파", "두부"], expiring_names=["두부"])
    assert [m["name"] for m in result["menus"]] == ["B", "A"]
    assert result["menus"][0]["expiring_used"] == ["두부"]


def test_finance_page_prefills_from_meal_shortcut(client):
    page = client.get("/finance?date=2030-01-08&type=지출&category=식비&memo=학식%20제육").get_data(as_text=True)
    assert 'value="학식 제육"' in page
    assert "외식 기록" in page


# ----- 이미지·PDF 공지 -----

def test_notice_file_requires_key(client):
    res = client.post("/api/ai/notice-file",
                      data={"file": (io.BytesIO(b"%PDF-1.4"), "notice.pdf")}, content_type="multipart/form-data")
    assert res.status_code == 503


def test_notice_file_rejects_unsupported_type(client, monkeypatch):
    monkeypatch.setenv("GOOGLE_API_KEY", "test-key")
    res = client.post("/api/ai/notice-file",
                      data={"file": (io.BytesIO(b"x"), "notice.docx")}, content_type="multipart/form-data")
    assert res.status_code == 400


def test_notice_file_sends_attachment_to_model(client, monkeypatch):
    from ai import notice as notice_mod

    monkeypatch.setenv("GOOGLE_API_KEY", "test-key")
    seen = {}

    def fake(prompt, schema, retries=1, attachment=None):
        seen["attachment"] = attachment
        return {"title": "PDF 과제", "due_date": "2030-01-10", "due_time": "18:00",
                "priority": "중", "tasks": [{"title": "읽기", "estimated_minutes": 30}]}

    monkeypatch.setattr(notice_mod, "generate_json", fake)
    res = client.post("/api/ai/notice-file",
                      data={"file": (io.BytesIO(b"%PDF-1.4 test"), "notice.pdf")},
                      content_type="multipart/form-data")

    assert res.status_code == 200
    assert res.get_json()["title"] == "PDF 과제"
    assert seen["attachment"]["mime"] == "application/pdf"
    assert seen["attachment"]["data"] == b"%PDF-1.4 test"
