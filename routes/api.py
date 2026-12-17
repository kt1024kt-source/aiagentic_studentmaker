from datetime import date, datetime, timedelta

from flask import Blueprint, jsonify, request

from ai.agent import clean_messages, run_chat
from ai.client import AIUnavailable
from ai.explain import explain_plan
from ai.finance_comment import finance_comment
from ai.exercise_comment import exercise_comment
from ai.log import write_log
from ai.menu import recommend_menus
from ai.notice import analyze_notice
from ai.today import get_today
from db import db, now_kst, today_kst
from models import (
    SCHEDULE_TYPES,
    Assignment,
    AssignmentTask,
    Exercise,
    Favorite,
    Finance,
    Ingredient,
    Meal,
    MealIngredient,
    Schedule,
    UserSetting,
    WorkBlock,
)
from services.conflicts import find_conflicts, suggest_alternative
from services.diet import create_meal, meals_between, parse_ingredient_form, parse_meal_form, sorted_ingredients
from services.favorites import ensure_room, parse_favorite_form
from services.weather import current_weather
from services.finance_import import parse_bank_csv, read_upload
from services.exercise import (
    apply_exercise_plan,
    exercises_between,
    parse_exercise_form,
    parse_week,
    recommend_exercise_blocks,
    trend,
    week_summary,
)
from services.assignments import (
    due_events,
    new_task,
    parse_assignment_form,
    parse_task_data,
    reorder_tasks,
)
from services.finance import list_transactions, month_summary, parse_finance_form, parse_month
from services.planner import apply_plan, build_plan, plan_to_json, work_block_events
from services.recurrence import expand_schedules

api_bp = Blueprint("api", __name__)


@api_bp.errorhandler(ValueError)
def handle_value_error(error):
    return jsonify(error=str(error)), 400


@api_bp.get("/events")
def list_events():
    range_start = _date_arg("start")
    range_end = _date_arg("end")
    schedules = Schedule.query.all()
    events = (
        expand_schedules(schedules, range_start, range_end)
        + due_events(range_start, range_end)
        + work_block_events(range_start, range_end)
    )
    return jsonify(sorted(events, key=lambda event: event["start"]))


@api_bp.get("/schedules/<int:schedule_id>")
def get_schedule(schedule_id):
    return jsonify(db.get_or_404(Schedule, schedule_id).to_dict())


@api_bp.post("/schedules")
def create_schedule():
    schedule = Schedule()
    apply_payload(schedule, request.get_json(silent=True))
    db.session.add(schedule)
    db.session.commit()
    return jsonify(_with_conflicts(schedule)), 201


@api_bp.put("/schedules/<int:schedule_id>")
def update_schedule(schedule_id):
    schedule = db.get_or_404(Schedule, schedule_id)
    apply_payload(schedule, request.get_json(silent=True))
    db.session.commit()
    return jsonify(_with_conflicts(schedule))


def _with_conflicts(schedule):
    """저장 결과에 겹치는 일정과 빈 시간 대안을 붙인다. 저장은 막지 않고 알려만 준다."""
    body = schedule.to_dict()
    conflicts = find_conflicts(schedule)
    body["conflicts"] = conflicts
    body["suggestion"] = suggest_alternative(schedule, _parse_iso(conflicts[0]["start"])) if conflicts else None
    return body


def _parse_iso(value):
    return datetime.fromisoformat(value)


@api_bp.delete("/schedules/<int:schedule_id>")
def delete_schedule(schedule_id):
    db.session.delete(db.get_or_404(Schedule, schedule_id))
    db.session.commit()
    return "", 204


@api_bp.post("/assignments/<int:assignment_id>/tasks")
def create_task(assignment_id):
    assignment = db.get_or_404(Assignment, assignment_id)
    task = new_task(assignment, parse_task_data(request.get_json(silent=True)))
    db.session.add(task)
    db.session.commit()
    return jsonify(task.to_dict()), 201


@api_bp.put("/tasks/<int:task_id>")
def update_task(task_id):
    task = db.get_or_404(AssignmentTask, task_id)
    data = request.get_json(silent=True)
    values = parse_task_data(data, task)
    for key, value in values.items():
        setattr(task, key, value)
    db.session.commit()
    return jsonify(task.to_dict())


@api_bp.delete("/tasks/<int:task_id>")
def delete_task(task_id):
    task = db.get_or_404(AssignmentTask, task_id)
    WorkBlock.query.filter_by(task_id=task.id).delete()
    db.session.delete(task)
    db.session.commit()
    return "", 204


@api_bp.put("/assignments/<int:assignment_id>/tasks/order")
def update_task_order(assignment_id):
    assignment = db.get_or_404(Assignment, assignment_id)
    data = request.get_json(silent=True) or {}
    reorder_tasks(assignment, [int(task_id) for task_id in data.get("ids", [])])
    db.session.commit()
    return jsonify([task.to_dict() for task in assignment.tasks])


@api_bp.post("/assignments/<int:assignment_id>/plan")
def propose_plan(assignment_id):
    """작업 일정 제안. 저장하지 않는다. AI 설명은 키가 있을 때만 붙고, 없으면 규칙 기반 근거만 간다."""
    assignment = db.get_or_404(Assignment, assignment_id)
    result = plan_to_json(build_plan(assignment, UserSetting.get()))
    if result["blocks"] or result["shortfall"]:
        due_label = f"{assignment.due_at:%m/%d %H:%M}"
        result["explanation"] = explain_plan(assignment.title, due_label, result)
    else:
        result["explanation"] = None
    return jsonify(result)


@api_bp.post("/ai/notice")
def analyze_notice_api():
    """공지 텍스트 → 과제 초안. 저장하지 않고 확인 폼에 채울 값만 돌려준다."""
    data = request.get_json(silent=True) or {}
    text = (data.get("text") or "").strip()
    if not text:
        raise ValueError("공지 내용을 붙여넣어 주세요.")
    try:
        return jsonify(analyze_notice(text, today_kst()))
    except AIUnavailable as error:
        return jsonify(error=str(error)), 503


@api_bp.post("/assignments")
def create_assignment_api():
    """확인 폼에서 「등록」을 누르면 과제와 체크리스트를 한 번에 저장한다."""
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        raise ValueError("요청 본문이 올바르지 않습니다.")

    fields = parse_assignment_form(data)
    assignment = Assignment(
        **fields,
        ai_generated=bool(data.get("ai_generated")),
        source_text=(data.get("source_text") or "")[:5000],
    )
    assignment.tasks = [
        AssignmentTask(position=position, **parse_task_data(item))
        for position, item in enumerate(data.get("tasks") or [])
    ]
    db.session.add(assignment)
    db.session.commit()
    return jsonify(id=assignment.id), 201


@api_bp.post("/assignments/<int:assignment_id>/plan/apply")
def save_plan(assignment_id):
    """사용자가 고른 제안 블록을 캘린더에 반영한다. 기존 AI 블록은 교체된다."""
    assignment = db.get_or_404(Assignment, assignment_id)
    data = request.get_json(silent=True) or {}
    selected = [parse_block(item) for item in data.get("blocks", [])]
    apply_plan(assignment, selected)
    db.session.commit()
    return jsonify(saved=len(selected))


@api_bp.delete("/assignments/<int:assignment_id>/work-blocks")
def clear_work_blocks(assignment_id):
    db.get_or_404(Assignment, assignment_id)
    WorkBlock.query.filter_by(assignment_id=assignment_id, source="AI").delete()
    db.session.commit()
    return "", 204


@api_bp.get("/finance")
def list_finance():
    first = parse_month(request.args.get("month"))
    return jsonify([row.to_dict() for row in list_transactions(first)])


@api_bp.post("/finance")
def create_finance():
    row = Finance(**parse_finance_form(request.get_json(silent=True)))
    db.session.add(row)
    db.session.commit()
    return jsonify(row.to_dict()), 201


@api_bp.delete("/finance/<int:finance_id>")
def delete_finance(finance_id):
    db.session.delete(db.get_or_404(Finance, finance_id))
    db.session.commit()
    return "", 204


@api_bp.get("/finance/summary")
def finance_summary():
    return jsonify(month_summary(parse_month(request.args.get("month"))))


@api_bp.post("/ai/finance-summary")
def ai_finance_summary():
    data = request.get_json(silent=True) or {}
    summary = month_summary(parse_month(data.get("month")))
    return jsonify(summary=summary, comment=finance_comment(summary))


@api_bp.get("/ai/today")
def ai_today():
    return jsonify(get_today(today_kst()))


@api_bp.post("/ai/chat")
def ai_chat():
    """대화 한 턴. 대화 내용은 서버에 저장하지 않고, 요청마다 클라이언트가 최근 대화를 보낸다."""
    data = request.get_json(silent=True) or {}
    messages = clean_messages(data.get("messages"))
    try:
        result = run_chat(messages, today_kst())
    except AIUnavailable as error:
        return jsonify(error=str(error)), 503
    write_log("chat", messages[-1]["text"], result["reply"])
    return jsonify(result)


@api_bp.post("/ai/feedback")
def ai_feedback():
    """제안 카드를 반영했는지 기록한다."""
    data = request.get_json(silent=True) or {}
    kind = str(data.get("kind") or "")[:20]
    title = str(data.get("title") or "")[:100]
    write_log("feedback", f"{kind}: {title}", "", approved=bool(data.get("approved")))
    return "", 204


@api_bp.get("/ingredients")
def list_ingredients():
    return jsonify([item.to_dict() for item in sorted_ingredients()])


@api_bp.post("/ingredients")
def create_ingredient():
    item = Ingredient(**parse_ingredient_form(request.get_json(silent=True)))
    db.session.add(item)
    db.session.commit()
    return jsonify(item.to_dict()), 201


@api_bp.put("/ingredients/<int:ingredient_id>")
def update_ingredient(ingredient_id):
    item = db.get_or_404(Ingredient, ingredient_id)
    for key, value in parse_ingredient_form(request.get_json(silent=True)).items():
        setattr(item, key, value)
    db.session.commit()
    return jsonify(item.to_dict())


@api_bp.delete("/ingredients/<int:ingredient_id>")
def delete_ingredient(ingredient_id):
    item = db.get_or_404(Ingredient, ingredient_id)
    MealIngredient.query.filter_by(ingredient_id=item.id).delete()
    db.session.delete(item)
    db.session.commit()
    return "", 204


@api_bp.get("/meals")
def list_meals():
    end = _day_arg("end", today_kst())
    start = _day_arg("start", end - timedelta(days=6))
    return jsonify([meal.to_dict() for meal in meals_between(start, end)])


@api_bp.post("/meals")
def create_meal_api():
    meal = create_meal(parse_meal_form(request.get_json(silent=True)))
    db.session.add(meal)
    db.session.commit()
    return jsonify(meal.to_dict()), 201


@api_bp.delete("/meals/<int:meal_id>")
def delete_meal(meal_id):
    db.session.delete(db.get_or_404(Meal, meal_id))
    db.session.commit()
    return "", 204


@api_bp.post("/ai/menu")
def ai_menu():
    """냉장고 재료로 메뉴 제안. 참고용이며 저장하지 않는다."""
    items = [
        {
            "name": item.name,
            "quantity": item.quantity,
            "unit": item.unit,
            "expires_on": item.expires_on.isoformat() if item.expires_on else None,
        }
        for item in sorted_ingredients()
    ]
    if not items:
        raise ValueError("재료를 먼저 등록해 주세요.")
    try:
        return jsonify(recommend_menus(items, today_kst()))
    except AIUnavailable as error:
        return jsonify(error=str(error)), 503


@api_bp.get("/exercises")
def list_exercises():
    start = parse_week(request.args.get("week"), today_kst())
    start = start - timedelta(days=start.weekday())
    return jsonify([row.to_dict() for row in exercises_between(start, start + timedelta(days=6))])


@api_bp.post("/exercises")
def create_exercise():
    row = Exercise(**parse_exercise_form(request.get_json(silent=True)))
    db.session.add(row)
    db.session.commit()
    return jsonify(row.to_dict()), 201


@api_bp.delete("/exercises/<int:exercise_id>")
def delete_exercise(exercise_id):
    db.session.delete(db.get_or_404(Exercise, exercise_id))
    db.session.commit()
    return "", 204


@api_bp.get("/exercises/summary")
def exercise_summary():
    return jsonify(week_summary(parse_week(request.args.get("week"), today_kst())))


@api_bp.get("/exercises/trend")
def exercise_trend():
    return jsonify(trend(parse_week(request.args.get("end"), today_kst())))


@api_bp.post("/ai/exercise-summary")
def ai_exercise_summary():
    data = request.get_json(silent=True) or {}
    day = parse_week(data.get("week"), today_kst())
    summary = week_summary(day)
    trend_data = trend(day)
    return jsonify(summary=summary, comment=exercise_comment(summary, trend_data))


@api_bp.post("/finance/import")
def preview_finance_import():
    """은행 CSV 미리보기. 파일은 저장하지 않고 읽은 거래만 돌려준다."""
    upload = request.files.get("file")
    if upload is None or not upload.filename:
        raise ValueError("CSV 파일을 선택해 주세요.")
    if not upload.filename.lower().endswith(".csv"):
        raise ValueError("CSV 파일만 가져올 수 있습니다.")
    rows = parse_bank_csv(read_upload(upload))
    return jsonify(rows=rows, count=len(rows))


@api_bp.post("/finance/import/save")
def save_finance_import():
    data = request.get_json(silent=True) or {}
    rows = data.get("rows") or []
    if not rows:
        raise ValueError("저장할 거래가 없습니다.")
    values = [parse_finance_form(row) for row in rows[:2000]]
    for item in values:
        db.session.add(Finance(**item, input_method="CSV"))
    db.session.commit()
    return jsonify(saved=len(values)), 201


@api_bp.patch("/work-blocks/<int:block_id>")
def update_work_block(block_id):
    block = db.get_or_404(WorkBlock, block_id)
    data = request.get_json(silent=True) or {}
    block.done = bool(data.get("done"))
    db.session.commit()
    return jsonify(id=block.id, done=block.done)


@api_bp.post("/exercises/plan")
def propose_exercise_plan():
    """주간 운동 목표에 맞춰 빈 시간을 제안한다. 저장하지 않는다."""
    setting = UserSetting.get()
    return jsonify(recommend_exercise_blocks(now_kst(), setting.weekly_exercise_goal))


@api_bp.post("/exercises/plan/apply")
def save_exercise_plan():
    data = request.get_json(silent=True) or {}
    saved = apply_exercise_plan(
        [parse_block_times(item) for item in data.get("blocks", [])],
        now_kst(),
    )
    db.session.commit()
    return jsonify(saved=saved), 201


@api_bp.post("/ai/notice-file")
def analyze_notice_file():
    """이미지나 PDF 공지를 읽어 과제 초안을 만든다. 저장하지 않는다."""
    upload = request.files.get("file")
    if upload is None or not upload.filename:
        raise ValueError("공지 파일을 선택해 주세요.")
    name = upload.filename.lower()
    mime = next((value for ext, value in NOTICE_MIME.items() if name.endswith(ext)), None)
    if mime is None:
        raise ValueError("이미지(PNG, JPG) 또는 PDF 파일만 올릴 수 있습니다.")
    raw = upload.read(MAX_NOTICE_BYTES + 1)
    if len(raw) > MAX_NOTICE_BYTES:
        raise ValueError("파일은 5MB 이하만 올릴 수 있습니다.")
    try:
        return jsonify(analyze_notice(None, today_kst(), attachment={"mime": mime, "data": raw}))
    except AIUnavailable as error:
        return jsonify(error=str(error)), 503


NOTICE_MIME = {".png": "image/png", ".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".pdf": "application/pdf"}
MAX_NOTICE_BYTES = 5 * 1024 * 1024


def parse_block_times(item):
    if not isinstance(item, dict):
        raise ValueError("운동 시간 형식이 올바르지 않습니다.")
    try:
        return {
            "start": datetime.fromisoformat(item["start"]).replace(tzinfo=None),
            "end": datetime.fromisoformat(item["end"]).replace(tzinfo=None),
        }
    except (KeyError, TypeError, ValueError):
        raise ValueError("운동 시간 형식이 올바르지 않습니다.")


@api_bp.get("/weather")
def weather():
    data = current_weather()
    if data is None:
        return jsonify(error="날씨 정보를 불러오지 못했습니다."), 503
    return jsonify(data)


@api_bp.get("/favorites")
def list_favorites():
    return jsonify([item.to_dict() for item in Favorite.query.order_by(Favorite.id).all()])


@api_bp.post("/favorites")
def create_favorite():
    ensure_room()
    item = Favorite(**parse_favorite_form(request.get_json(silent=True)))
    db.session.add(item)
    db.session.commit()
    return jsonify(item.to_dict()), 201


@api_bp.delete("/favorites/<int:favorite_id>")
def delete_favorite(favorite_id):
    db.session.delete(db.get_or_404(Favorite, favorite_id))
    db.session.commit()
    return "", 204


def _day_arg(name, default):
    value = request.args.get(name)
    if not value:
        return default
    try:
        return date.fromisoformat(value)
    except ValueError:
        raise ValueError(f"{name} 날짜 형식은 YYYY-MM-DD 여야 합니다.")


def parse_block(item):
    if not isinstance(item, dict):
        raise ValueError("작업 블록 형식이 올바르지 않습니다.")
    try:
        return {
            "task_id": int(item["task_id"]),
            "start": datetime.fromisoformat(item["start"]).replace(tzinfo=None),
            "end": datetime.fromisoformat(item["end"]).replace(tzinfo=None),
        }
    except (KeyError, TypeError, ValueError):
        raise ValueError("작업 블록 시간 형식이 올바르지 않습니다.")


def apply_payload(schedule, data):
    """검증을 모두 통과한 뒤에만 값을 바꾼다."""
    if not isinstance(data, dict):
        raise ValueError("요청 본문이 올바르지 않습니다.")

    title = (data.get("title") or "").strip()
    if not title:
        raise ValueError("제목을 입력해 주세요.")

    schedule_type = data.get("type") or "기타"
    if schedule_type not in SCHEDULE_TYPES:
        raise ValueError("일정 유형이 올바르지 않습니다.")

    start = _datetime_value(data.get("start"))
    end = _datetime_value(data.get("end"))
    if end <= start:
        raise ValueError("종료 시간은 시작 시간보다 늦어야 합니다.")

    is_fixed = bool(data.get("is_fixed"))
    weekdays = []
    repeat_start = repeat_end = None
    if is_fixed:
        if end.date() != start.date():
            raise ValueError("고정 일정은 같은 날 안에서 끝나야 합니다.")
        weekdays = sorted({int(day) for day in data.get("weekdays") or []})
        if not weekdays or any(day < 0 or day > 6 for day in weekdays):
            raise ValueError("반복 요일을 하나 이상 선택해 주세요.")

        setting = UserSetting.get()
        repeat_start = _date_value(data.get("repeat_start")) if data.get("repeat_start") else setting.semester_start
        repeat_end = _date_value(data.get("repeat_end")) if data.get("repeat_end") else setting.semester_end
        if repeat_end < repeat_start:
            raise ValueError("반복 종료일은 반복 시작일보다 늦어야 합니다.")
        exceptions = sorted({_date_value(item) for item in data.get("exception_dates") or []})
        schedule.exception_dates = ",".join(day.isoformat() for day in exceptions)
    else:
        schedule.exception_dates = ""

    schedule.title = title
    schedule.type = schedule_type
    schedule.color = data.get("color") or "#4f7cff"
    schedule.memo = data.get("memo") or ""
    schedule.start_at = start
    schedule.end_at = end
    schedule.is_fixed = is_fixed
    schedule.repeat_weekdays = ",".join(str(day) for day in weekdays)
    schedule.repeat_start = repeat_start
    schedule.repeat_end = repeat_end


def _datetime_value(value):
    try:
        return datetime.fromisoformat(value).replace(tzinfo=None)
    except (TypeError, ValueError):
        raise ValueError("날짜·시간 형식이 올바르지 않습니다.")


def _date_value(value):
    try:
        return date.fromisoformat(value)
    except (TypeError, ValueError):
        raise ValueError("날짜 형식이 올바르지 않습니다.")


def _date_arg(name):
    value = request.args.get(name)
    if not value:
        raise ValueError(f"{name} 날짜가 필요합니다.")
    return _date_value(value[:10])
