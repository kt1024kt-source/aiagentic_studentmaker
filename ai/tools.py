from datetime import date, datetime, time, timedelta

from db import db, now_kst
from models import Assignment, Schedule, UserSetting
from services.assignments import d_day_label, parse_assignment_form, parse_task_data
from services.diet import expiry_label, sorted_ingredients
from services.exercise import parse_week, week_summary
from services.finance import month_summary, parse_month
from services.free_slots import SLOT, free_slot_starts
from services.planner import build_plan, busy_intervals, plan_to_json
from services.recurrence import expand_schedules

MAX_RANGE_DAYS = 31
MAX_FREE_SLOTS = 20

_DATE = {"type": "STRING", "description": "YYYY-MM-DD"}

DECLARATIONS = [
    {
        "name": "get_schedules",
        "description": "기간 안의 일정을 조회한다. 고정 일정은 반복을 펼친 결과다.",
        "parameters": {
            "type": "OBJECT",
            "properties": {
                "from": {**_DATE, "description": "시작일 YYYY-MM-DD"},
                "to": {**_DATE, "description": "종료일 YYYY-MM-DD (포함)"},
            },
            "required": ["from", "to"],
        },
    },
    {
        "name": "get_assignments",
        "description": "과제 목록과 진행률을 조회한다.",
        "parameters": {
            "type": "OBJECT",
            "properties": {
                "status": {
                    "type": "STRING",
                    "enum": ["open", "done", "all"],
                    "description": "open=진행 중, done=완료, all=전체",
                },
            },
        },
    },
    {
        "name": "find_free_slots",
        "description": "기간 안에서 일정이 없는 빈 시간을 계산한다. 수면 시간은 제외된다.",
        "parameters": {
            "type": "OBJECT",
            "properties": {
                "from": {**_DATE, "description": "시작일 YYYY-MM-DD"},
                "to": {**_DATE, "description": "종료일 YYYY-MM-DD (포함)"},
                "min_minutes": {"type": "INTEGER", "description": "최소 길이(분), 기본 60"},
            },
            "required": ["from", "to"],
        },
    },
    {
        "name": "get_finance_summary",
        "description": "월 소비 합계, 카테고리별 지출, 예산 사용률을 조회한다.",
        "parameters": {
            "type": "OBJECT",
            "properties": {"month": {"type": "STRING", "description": "YYYY-MM, 생략하면 이번 달"}},
        },
    },
    {
        "name": "propose_assignment",
        "description": "과제를 등록하자는 제안을 만든다. 실제 저장은 사용자가 승인한다.",
        "parameters": {
            "type": "OBJECT",
            "properties": {
                "title": {"type": "STRING", "description": "과제명"},
                "subject": {"type": "STRING", "description": "과목명"},
                "due_date": _DATE,
                "due_time": {"type": "STRING", "description": "HH:MM, 생략하면 23:59"},
                "priority": {"type": "STRING", "enum": ["상", "중", "하"]},
                "tasks": {
                    "type": "ARRAY",
                    "items": {
                        "type": "OBJECT",
                        "properties": {
                            "title": {"type": "STRING"},
                            "estimated_minutes": {"type": "INTEGER"},
                        },
                        "required": ["title", "estimated_minutes"],
                    },
                },
            },
            "required": ["title", "due_date"],
        },
    },
    {
        "name": "get_ingredients",
        "description": "냉장고 재료 목록과 유통기한 상태를 조회한다.",
        "parameters": {"type": "OBJECT", "properties": {}},
    },
    {
        "name": "get_exercise_summary",
        "description": "한 주(월~일)의 운동 횟수, 총 시간, 요일별·유형별 시간을 조회한다.",
        "parameters": {
            "type": "OBJECT",
            "properties": {"week": {**_DATE, "description": "그 주에 속한 아무 날짜, 생략하면 이번 주"}},
        },
    },
    {
        "name": "propose_work_plan",
        "description": "과제의 작업 일정을 빈 시간에 배치해 제안한다. 저장은 사용자가 승인한다.",
        "parameters": {
            "type": "OBJECT",
            "properties": {"assignment_id": {"type": "INTEGER", "description": "과제 번호"}},
            "required": ["assignment_id"],
        },
    },
]


def execute_tool(name, args, today):
    """도구를 실행한다. (모델에 돌려줄 결과, 참조 데이터 표시 문구, 제안 카드) 를 돌려준다."""
    handler = HANDLERS.get(name)
    if handler is None:
        return {"error": f"알 수 없는 도구: {name}"}, None, None
    try:
        return handler(args or {}, today)
    except (ValueError, KeyError, TypeError) as error:
        return {"error": str(error) or "잘못된 인자입니다."}, None, None


def _day(value):
    try:
        return date.fromisoformat(str(value))
    except ValueError:
        raise ValueError("날짜 형식은 YYYY-MM-DD 여야 합니다.")


def _range(args):
    start = _day(args.get("from"))
    end = _day(args.get("to"))
    if end < start:
        raise ValueError("종료일이 시작일보다 빠릅니다.")
    if (end - start).days + 1 > MAX_RANGE_DAYS:
        raise ValueError(f"조회 기간은 최대 {MAX_RANGE_DAYS}일입니다.")
    return start, end


def get_schedules(args, today):
    start, end = _range(args)
    events = expand_schedules(Schedule.query.all(), start, end + timedelta(days=1))
    items = [
        {"title": e["title"], "start": e["start"], "end": e["end"], "type": e["type"]}
        for e in events
    ]
    return {"events": items}, f"일정 {start}~{end}", None


def get_assignments(args, today):
    status = args.get("status") or "open"
    if status not in ("open", "done", "all"):
        raise ValueError("status 는 open, done, all 중 하나여야 합니다.")

    items = []
    for assignment in Assignment.query.order_by(Assignment.due_at).all():
        if status == "open" and assignment.is_done:
            continue
        if status == "done" and not assignment.is_done:
            continue
        next_task = next((task.title for task in assignment.tasks if not task.done), None)
        items.append({
            "id": assignment.id,
            "title": assignment.title,
            "subject": assignment.subject,
            "due": assignment.due_at.strftime("%Y-%m-%d %H:%M"),
            "d_day": d_day_label(assignment.due_at, today),
            "progress_percent": assignment.progress,
            "next_task": next_task,
        })
    return {"assignments": items}, "과제 목록", None


def find_free_slots(args, today):
    start, end = _range(args)
    min_minutes = min(max(int(args.get("min_minutes") or 60), 30), 480)

    window_start = max(datetime.combine(start, time.min), now_kst())
    window_end = datetime.combine(end + timedelta(days=1), time.min)
    if window_start >= window_end:
        return {"free_slots": []}, f"빈 시간 {start}~{end}", None

    setting = UserSetting.get()
    busy = busy_intervals(window_start, window_end)
    slots = free_slot_starts(window_start, window_end, busy, setting.sleep_start, setting.sleep_end)

    runs = []
    for slot in slots:
        if runs and runs[-1][1] == slot:
            runs[-1][1] = slot + SLOT
        else:
            runs.append([slot, slot + SLOT])

    free = [
        {
            "start": run_start.isoformat(timespec="minutes"),
            "end": run_end.isoformat(timespec="minutes"),
            "minutes": int((run_end - run_start).total_seconds() // 60),
        }
        for run_start, run_end in runs
        if (run_end - run_start).total_seconds() // 60 >= min_minutes
    ]
    return {"free_slots": free[:MAX_FREE_SLOTS]}, f"빈 시간 {start}~{end}", None


def get_finance_summary(args, today):
    summary = month_summary(parse_month(args.get("month")))
    return {"summary": summary}, f"소비 {summary['month']}", None


def propose_assignment(args, today):
    payload = {
        "title": args.get("title") or "",
        "subject": args.get("subject") or "",
        "due_date": args.get("due_date") or "",
        "due_time": args.get("due_time") or "23:59",
        "priority": args.get("priority") or "중",
        "description": "",
        "tasks": [],
    }
    # 저장과 같은 규칙으로 검증한다. 틀리면 모델에 오류를 돌려준다.
    parse_assignment_form(payload)
    for item in args.get("tasks") or []:
        values = parse_task_data(item)
        payload["tasks"].append({"title": values["title"], "estimated_minutes": values["estimated_minutes"]})

    proposal = {
        "kind": "assignment",
        "title": payload["title"],
        "due": f"{payload['due_date']} {payload['due_time']}",
        "task_count": len(payload["tasks"]),
        "payload": {**payload, "ai_generated": True},
    }
    result = {"status": "제안을 만들었습니다. 사용자가 「반영」을 누르면 저장됩니다.", **{
        key: proposal[key] for key in ("title", "due", "task_count")
    }}
    return result, "과제 제안", proposal


def propose_work_plan(args, today):
    assignment = db.session.get(Assignment, int(args.get("assignment_id")))
    if assignment is None:
        raise ValueError("과제를 찾을 수 없습니다.")

    plan = plan_to_json(build_plan(assignment, UserSetting.get()))
    result = {
        "status": "작업 일정을 제안했습니다. 사용자가 「반영」을 누르면 저장됩니다.",
        "blocks": [{"title": b["title"], "label": b["label"], "minutes": b["minutes"]} for b in plan["blocks"]],
        "shortfall": plan["shortfall"],
    }
    if not plan["blocks"]:
        return result, f"작업 일정 「{assignment.title}」", None

    proposal = {
        "kind": "work_plan",
        "assignment_id": assignment.id,
        "title": assignment.title,
        "blocks": plan["blocks"],
        "shortfall": plan["shortfall"],
    }
    return result, f"작업 일정 「{assignment.title}」", proposal


def get_ingredients(args, today):
    items = [
        {
            "name": item.name,
            "quantity": item.quantity,
            "unit": item.unit,
            "expires_on": item.expires_on.isoformat() if item.expires_on else None,
            "expiry_status": expiry_label(item, today),
        }
        for item in sorted_ingredients()
    ]
    return {"ingredients": items}, "냉장고 재료", None


def get_exercise_summary(args, today):
    day = parse_week(args.get("week"), today)
    summary = week_summary(day)
    return {"summary": summary}, f"운동 {summary['week_start']} 주", None


HANDLERS = {
    "get_schedules": get_schedules,
    "get_assignments": get_assignments,
    "find_free_slots": find_free_slots,
    "get_finance_summary": get_finance_summary,
    "get_ingredients": get_ingredients,
    "get_exercise_summary": get_exercise_summary,
    "propose_assignment": propose_assignment,
    "propose_work_plan": propose_work_plan,
}
