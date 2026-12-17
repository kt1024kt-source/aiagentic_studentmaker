from datetime import date, timedelta

from flask import Blueprint, redirect, render_template, request, url_for

from db import db, today_kst
from models import (
    EXERCISE_KINDS,
    FINANCE_CATEGORIES,
    MEAL_TYPES,
    PRIORITIES,
    SCHEDULE_TYPES,
    WEEKDAY_NAMES,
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
from ai.client import ai_enabled
from sample_data import load_sample_data
from services.assignments import URGENT_DAYS, d_day_label, days_left, parse_assignment_form
from services.finance import (
    list_transactions,
    month_summary,
    parse_month,
    shift_month,
    today_totals,
)
from services.diet import expiry_label, expiring_ingredients, meals_between, sorted_ingredients
from services.exercise import exercises_between, parse_week, trend, week_summary
from services.planner import format_range, work_blocks_on
from services.recurrence import expand_schedules

pages_bp = Blueprint("pages", __name__)


@pages_bp.get("/")
def index():
    return redirect(url_for("pages.dashboard"))


@pages_bp.get("/dashboard")
def dashboard():
    today = today_kst()
    today_schedules = expand_schedules(Schedule.query.all(), today, today + timedelta(days=1))
    open_assignments = [a for a in Assignment.query.order_by(Assignment.due_at).all() if not a.is_done]
    urgent = [a for a in open_assignments if 0 <= days_left(a.due_at, today) <= URGENT_DAYS]

    total = sum(a.total_tasks for a in open_assignments)
    done = sum(a.done_tasks for a in open_assignments)
    overall_progress = round(done * 100 / total) if total else 0

    return render_template(
        "dashboard.html",
        active="dashboard",
        today=today,
        today_schedules=today_schedules,
        today_blocks=work_blocks_on(today),
        urgent=urgent,
        open_assignments=open_assignments[:3],
        open_total=len(open_assignments),
        overall_progress=overall_progress,
        urgent_days=URGENT_DAYS,
        d_day_label=d_day_label,
        days_left=days_left,
        finance_today=today_totals(today),
        finance_month=month_summary(parse_month()),
        diet_today=meals_between(today, today),
        expiring=expiring_ingredients(today),
        expiry_label=lambda item: expiry_label(item, today),
        exercise_today=exercises_between(today, today),
        favorites=Favorite.query.order_by(Favorite.id).all(),
        ai_enabled=ai_enabled(),
    )


@pages_bp.get("/finance")
def finance():
    try:
        first = parse_month(request.args.get("month"))
    except ValueError:
        first = parse_month()
    return render_template(
        "finance.html",
        active="finance",
        summary=month_summary(first),
        rows=list_transactions(first),
        categories=FINANCE_CATEGORIES,
        today=today_kst(),
        prev_month=shift_month(first, -1).strftime("%Y-%m"),
        next_month=shift_month(first, 1).strftime("%Y-%m"),
        ai_enabled=ai_enabled(),
        # 식단에서 「소비에 기록」으로 넘어온 값으로 빠른 입력을 미리 채운다
        prefill={key: request.args.get(key, "") for key in ("date", "type", "category", "memo", "amount")},
    )


@pages_bp.get("/diet")
def diet():
    today = today_kst()
    return render_template(
        "diet.html",
        active="diet",
        today=today,
        ingredients=sorted_ingredients(),
        expiry_label=lambda item: expiry_label(item, today),
        meals=meals_between(today - timedelta(days=6), today),
        meal_types=MEAL_TYPES,
        ai_enabled=ai_enabled(),
    )


@pages_bp.get("/exercise")
def exercise():
    today = today_kst()
    try:
        day = parse_week(request.args.get("week"), today)
    except ValueError:
        day = today
    start = day - timedelta(days=day.weekday())
    return render_template(
        "exercise.html",
        active="exercise",
        today=today,
        summary=week_summary(day),
        trend=trend(day),
        rows=exercises_between(start, start + timedelta(days=6)),
        kinds=EXERCISE_KINDS,
        prev_week=(start - timedelta(days=7)).isoformat(),
        next_week=(start + timedelta(days=7)).isoformat(),
        week_label=f"{start:%m/%d} ~ {start + timedelta(days=6):%m/%d}",
        ai_enabled=ai_enabled(),
        goal=UserSetting.get().weekly_exercise_goal,
    )


@pages_bp.get("/ai")
def ai_manager():
    return render_template("ai.html", active="ai", full_ai=True)


@pages_bp.get("/schedule")
def schedule():
    return render_template(
        "schedule.html",
        active="schedule",
        setting=UserSetting.get(),
        types=SCHEDULE_TYPES,
        weekday_names=WEEKDAY_NAMES,
    )


@pages_bp.get("/assignments")
def assignment_list():
    status = request.args.get("status", "open")
    assignments = Assignment.query.order_by(Assignment.due_at).all()
    if status == "done":
        assignments = [a for a in assignments if a.is_done]
    else:
        status = "open"
        assignments = [a for a in assignments if not a.is_done]
    return render_template(
        "assignments.html",
        active="assignments",
        status=status,
        assignments=assignments,
        d_day_label=d_day_label,
        ai_enabled=ai_enabled(),
    )


@pages_bp.get("/assignments/ai")
def assignment_ai():
    return render_template("assignment_ai.html", active="assignments", ai_enabled=ai_enabled())


@pages_bp.route("/assignments/new", methods=["GET", "POST"])
def assignment_new():
    if request.method == "POST":
        try:
            data = parse_assignment_form(request.form)
        except ValueError as error:
            return _render_form(None, request.form, str(error))
        assignment = Assignment(**data)
        db.session.add(assignment)
        db.session.commit()
        return redirect(url_for("pages.assignment_detail", assignment_id=assignment.id))
    return _render_form(None, _blank_values(), None)


@pages_bp.get("/assignments/<int:assignment_id>")
def assignment_detail(assignment_id):
    assignment = db.get_or_404(Assignment, assignment_id)
    return render_template(
        "assignment_detail.html",
        active="assignments",
        assignment=assignment,
        d_day=d_day_label(assignment.due_at),
        urgent=0 <= days_left(assignment.due_at) <= URGENT_DAYS,
        format_range=format_range,
    )


@pages_bp.route("/assignments/<int:assignment_id>/edit", methods=["GET", "POST"])
def assignment_edit(assignment_id):
    assignment = db.get_or_404(Assignment, assignment_id)
    if request.method == "POST":
        try:
            data = parse_assignment_form(request.form)
        except ValueError as error:
            return _render_form(assignment, request.form, str(error))
        for key, value in data.items():
            setattr(assignment, key, value)
        db.session.commit()
        return redirect(url_for("pages.assignment_detail", assignment_id=assignment.id))
    return _render_form(assignment, _values_of(assignment), None)


@pages_bp.post("/assignments/<int:assignment_id>/delete")
def assignment_delete(assignment_id):
    db.session.delete(db.get_or_404(Assignment, assignment_id))
    db.session.commit()
    return redirect(url_for("pages.assignment_list"))


@pages_bp.route("/settings", methods=["GET", "POST"])
def settings():
    setting = UserSetting.get()
    if request.method == "POST":
        apply_settings(setting, request.form)
        db.session.commit()
        return redirect(url_for("pages.settings", msg="saved"))
    return render_template(
        "settings.html",
        active="settings",
        setting=setting,
        types=SCHEDULE_TYPES,
        msg=request.args.get("msg"),
    )


@pages_bp.post("/settings/sample")
def sample_data():
    load_sample_data()
    return redirect(url_for("pages.settings", msg="sample"))


@pages_bp.post("/settings/reset")
def reset_data():
    MealIngredient.query.delete()
    Meal.query.delete()
    Ingredient.query.delete()
    Exercise.query.delete()
    Finance.query.delete()
    WorkBlock.query.delete()
    AssignmentTask.query.delete()
    Assignment.query.delete()
    Schedule.query.delete()
    db.session.commit()
    return redirect(url_for("pages.settings", msg="reset"))


def apply_settings(setting, form):
    setting.name = form.get("name", "").strip()[:50]
    setting.major = form.get("major", "").strip()[:100]
    setting.sleep_start = form.get("sleep_start") or "23:00"
    setting.sleep_end = form.get("sleep_end") or "07:00"
    setting.max_work_minutes = int(form.get("max_work_minutes") or 240)
    setting.preferred_time = form.get("preferred_time", "")
    setting.monthly_budget = int(form.get("monthly_budget") or 0)
    setting.weekly_exercise_goal = min(max(int(form.get("weekly_exercise_goal") or 3), 0), 14)
    setting.semester_start = date.fromisoformat(form["semester_start"])
    setting.semester_end = date.fromisoformat(form["semester_end"])


def _render_form(assignment, values, error):
    return render_template(
        "assignment_form.html",
        active="assignments",
        assignment=assignment,
        values=values,
        error=error,
        priorities=PRIORITIES,
    )


def _blank_values():
    return {"subject": "", "title": "", "description": "", "due_date": "", "due_time": "23:59", "priority": "중"}


def _values_of(assignment):
    return {
        "subject": assignment.subject,
        "title": assignment.title,
        "description": assignment.description,
        "due_date": assignment.due_at.date().isoformat(),
        "due_time": assignment.due_at.strftime("%H:%M"),
        "priority": assignment.priority,
    }
