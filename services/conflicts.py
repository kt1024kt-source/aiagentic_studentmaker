from datetime import datetime, timedelta

from db import db
from models import Assignment, Schedule, UserSetting, WorkBlock
from services.free_slots import SLOT, free_slot_starts
from services.recurrence import expand_schedules

MAX_WINDOW_DAYS = 366
MAX_CONFLICTS = 10


def schedule_window(schedule):
    """일정이 실제로 일어날 수 있는 날짜 범위. 고정 일정은 반복 기간, 일회성은 그 날."""
    if schedule.is_fixed:
        first = schedule.repeat_start or schedule.start_at.date()
        last = schedule.repeat_end or first
    else:
        first = last = schedule.start_at.date()
    last = min(last, first + timedelta(days=MAX_WINDOW_DAYS))
    return first, last


def find_conflicts(schedule):
    """이 일정의 발생 시각과 겹치는 다른 일정·작업 블록을 찾는다. 저장된 뒤에 호출한다."""
    first, last = schedule_window(schedule)
    end_day = last + timedelta(days=1)

    mine = expand_schedules([schedule], first, end_day)
    others = [item for item in Schedule.query.all() if item.id != schedule.id]
    theirs = [
        (event["title"], _parse(event["start"]), _parse(event["end"]))
        for event in expand_schedules(others, first, end_day)
    ]
    blocks = [
        ("작업 · " + (assignment.title if assignment else "과제"), block.start_at, block.end_at)
        for block, assignment in (
            (block, db.session.get(Assignment, block.assignment_id))
            for block in WorkBlock.query.filter(
                WorkBlock.start_at < datetime.combine(end_day, datetime.min.time()),
                WorkBlock.end_at > datetime.combine(first, datetime.min.time()),
            ).all()
        )
    ]

    conflicts = []
    for event in mine:
        start, end = _parse(event["start"]), _parse(event["end"])
        for title, other_start, other_end in theirs + blocks:
            if start < other_end and other_start < end:
                conflicts.append({
                    "title": title,
                    "start": other_start.isoformat(timespec="minutes"),
                    "end": other_end.isoformat(timespec="minutes"),
                })
                if len(conflicts) >= MAX_CONFLICTS:
                    return conflicts
    return conflicts


def suggest_alternative(schedule, conflict_start):
    """겹친 날의 같은 길이 빈 시간을 찾는다. 수면 시간과 다른 일정은 피한다."""
    setting = UserSetting.get()
    day = conflict_start.date()
    duration = schedule.end_at - schedule.start_at
    day_start = datetime.combine(day, datetime.min.time())
    day_end = day_start + timedelta(days=1)

    busy = [
        (_parse(event["start"]), _parse(event["end"]))
        for event in expand_schedules([item for item in Schedule.query.all() if item.id != schedule.id], day, day + timedelta(days=1))
    ]
    busy += [(block.start_at, block.end_at) for block in WorkBlock.query.all()
             if block.start_at < day_end and block.end_at > day_start]

    needed = int(duration.total_seconds() // (30 * 60))
    if needed <= 0:
        return None
    slots = set(free_slot_starts(day_start, day_end, busy, setting.sleep_start, setting.sleep_end))
    moment = day_start
    while moment + SLOT * needed <= day_end:
        if all(moment + SLOT * i in slots for i in range(needed)):
            return {"start": moment.isoformat(timespec="minutes"),
                    "end": (moment + SLOT * needed).isoformat(timespec="minutes")}
        moment += SLOT
    return None


def _parse(value):
    return datetime.fromisoformat(value)
