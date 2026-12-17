from datetime import datetime, time, timedelta

from db import today_kst
from models import PRIORITIES, Assignment, AssignmentTask

URGENT_DAYS = 3


def days_left(due_at, today=None):
    today = today or today_kst()
    return (due_at.date() - today).days


def d_day_label(due_at, today=None):
    days = days_left(due_at, today)
    if days == 0:
        return "D-day"
    if days > 0:
        return f"D-{days}"
    return f"마감 {-days}일 지남"


def parse_assignment_form(form):
    title = (form.get("title") or "").strip()[:100]
    if not title:
        raise ValueError("과제명을 입력해 주세요.")

    due_date = form.get("due_date") or ""
    due_time = form.get("due_time") or "23:59"
    try:
        due_at = datetime.fromisoformat(f"{due_date}T{due_time}")
    except ValueError:
        raise ValueError("마감일시 형식이 올바르지 않습니다.")

    priority = form.get("priority") or "중"
    if priority not in PRIORITIES:
        raise ValueError("우선순위가 올바르지 않습니다.")

    return {
        "subject": (form.get("subject") or "").strip()[:50],
        "title": title,
        "description": (form.get("description") or "").strip(),
        "due_at": due_at,
        "priority": priority,
    }


def parse_task_data(data, task=None):
    """검증을 통과한 값만 돌려준다. task가 주어지면 보내온 필드만 갱신한다."""
    if not isinstance(data, dict):
        raise ValueError("요청 본문이 올바르지 않습니다.")

    values = {}
    if "title" in data or task is None:
        title = (data.get("title") or "").strip()[:100]
        if not title:
            raise ValueError("체크리스트 항목 내용을 입력해 주세요.")
        values["title"] = title

    if "estimated_minutes" in data or task is None:
        try:
            minutes = int(data.get("estimated_minutes", 60))
        except (TypeError, ValueError):
            raise ValueError("예상 소요시간은 숫자(분)로 입력해 주세요.")
        if minutes < 0 or minutes > 1440:
            raise ValueError("예상 소요시간은 0~1440분 사이여야 합니다.")
        values["estimated_minutes"] = minutes

    if "done" in data:
        values["done"] = bool(data["done"])
    return values


def due_events(range_start, range_end):
    """캘린더에 표시할 과제 마감 항목. 마감 30분 전부터 마감 시각까지 블록으로 보인다."""
    assignments = Assignment.query.filter(
        Assignment.due_at >= datetime.combine(range_start, time.min),
        Assignment.due_at < datetime.combine(range_end, time.min),
    ).all()
    return [
        {
            "id": f"due-{assignment.id}",
            "assignment_id": assignment.id,
            "kind": "assignment",
            "title": f"마감 · {assignment.title}",
            "start": (assignment.due_at - timedelta(minutes=30)).isoformat(timespec="minutes"),
            "end": assignment.due_at.isoformat(timespec="minutes"),
            "color": "#ef4444",
            "type": "마감",
            "is_fixed": False,
            "memo": "",
        }
        for assignment in assignments
    ]


def reorder_tasks(assignment, ids):
    current = {task.id: task for task in assignment.tasks}
    if sorted(ids) != sorted(current):
        raise ValueError("체크리스트 순서 정보가 현재 항목과 맞지 않습니다.")
    for position, task_id in enumerate(ids):
        current[task_id].position = position


def next_position(assignment):
    return len(assignment.tasks)


def new_task(assignment, values):
    return AssignmentTask(assignment_id=assignment.id, position=next_position(assignment), **values)
