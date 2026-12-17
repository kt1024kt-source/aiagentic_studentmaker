from collections import defaultdict
from datetime import datetime, time, timedelta

from db import db, now_kst
from models import WEEKDAY_NAMES, Assignment, AssignmentTask, Schedule, WorkBlock
from services.free_slots import (
    SLOT,
    SLOT_MINUTES,
    free_slot_starts,
    in_preferred_window,
    overlaps,
    slots_for_minutes,
)
from services.recurrence import expand_schedules

WORK_COLOR = "#6366f1"


def busy_intervals(start, end, exclude_assignment_id=None):
    """start~end 사이에 이미 차 있는 시간. 고정·일회성 일정과 다른 과제의 작업 블록."""
    events = expand_schedules(Schedule.query.all(), start.date(), end.date() + timedelta(days=1))
    intervals = [(datetime.fromisoformat(e["start"]), datetime.fromisoformat(e["end"])) for e in events]

    query = WorkBlock.query.filter(WorkBlock.start_at < end, WorkBlock.end_at > start)
    if exclude_assignment_id is not None:
        query = query.filter(WorkBlock.assignment_id != exclude_assignment_id)
    intervals += [(block.start_at, block.end_at) for block in query.all()]
    return intervals


def build_plan(assignment, setting, now=None):
    """마감까지 빈 시간에 체크리스트 순서대로 작업을 배치한다. 저장하지 않고 제안만 돌려준다."""
    now = now or now_kst()
    due = assignment.due_at
    busy = busy_intervals(now, due, exclude_assignment_id=assignment.id)
    slots = free_slot_starts(now, due, busy, setting.sleep_start, setting.sleep_end)

    # [작업, 남은 칸 수]. 체크리스트 순서를 그대로 따른다.
    needs = [
        [task, slots_for_minutes(task.estimated_minutes)]
        for task in assignment.tasks
        if not task.done and task.estimated_minutes > 0
    ]
    day_cap = setting.max_work_minutes // SLOT_MINUTES
    used = defaultdict(int)

    preferred = setting.preferred_time
    preferred_slots = [s for s in slots if in_preferred_window(s, preferred)] if preferred else []
    other_slots = [s for s in slots if not preferred or not in_preferred_window(s, preferred)]

    preferred_blocks = _allocate(preferred_slots, needs, used, day_cap)
    blocks = preferred_blocks + _allocate(other_slots, needs, used, day_cap)
    shortfall = [
        {"task_id": task.id, "title": task.title, "minutes": left * SLOT_MINUTES}
        for task, left in needs
        if left > 0
    ]

    return {
        "blocks": blocks,
        "shortfall": shortfall,
        "reasons": _reasons(assignment, setting, blocks, shortfall, preferred_blocks, len(slots), len(busy)),
    }


def apply_plan(assignment, selected, now=None):
    """사용자가 고른 블록을 저장한다. 저장 전에 지금 기준으로 겹침을 다시 확인한다."""
    now = now or now_kst()
    tasks = {task.id: task for task in assignment.tasks}
    busy = busy_intervals(now, assignment.due_at, exclude_assignment_id=assignment.id)

    accepted = []
    for item in selected:
        if item["task_id"] not in tasks:
            raise ValueError("이 과제의 체크리스트 항목이 아닙니다.")
        start, end = item["start"], item["end"]
        if end <= start or start < now or end > assignment.due_at:
            raise ValueError("작업 시간이 현재 시각이나 마감 시각과 맞지 않습니다.")
        if overlaps(start, end, busy) or overlaps(start, end, [(b["start"], b["end"]) for b in accepted]):
            raise ValueError("다른 일정과 겹칩니다. 작업 일정을 다시 추천받아 주세요.")
        accepted.append({"task_id": item["task_id"], "start": start, "end": end})

    WorkBlock.query.filter_by(assignment_id=assignment.id, source="AI").delete()
    for item in accepted:
        db.session.add(
            WorkBlock(
                assignment_id=assignment.id,
                task_id=item["task_id"],
                start_at=item["start"],
                end_at=item["end"],
                source="AI",
            )
        )
    return accepted


def plan_to_json(plan):
    return {
        "blocks": [
            {
                "task_id": block["task"].id,
                "title": block["task"].title,
                "start": block["start"].isoformat(timespec="minutes"),
                "end": block["end"].isoformat(timespec="minutes"),
                "minutes": int((block["end"] - block["start"]).total_seconds() // 60),
                "label": format_range(block["start"], block["end"]),
            }
            for block in plan["blocks"]
        ],
        "shortfall": plan["shortfall"],
        "reasons": plan["reasons"],
    }


def work_block_events(range_start, range_end):
    blocks = WorkBlock.query.filter(
        WorkBlock.start_at < datetime.combine(range_end, time.min),
        WorkBlock.end_at >= datetime.combine(range_start, time.min),
    ).all()
    events = []
    for block in blocks:
        task = db.session.get(AssignmentTask, block.task_id) if block.task_id else None
        events.append({
            "id": f"wb-{block.id}",
            "kind": "work_block",
            "assignment_id": block.assignment_id,
            "title": f"작업 · {task.title if task else '과제'}",
            "start": block.start_at.isoformat(timespec="minutes"),
            "end": block.end_at.isoformat(timespec="minutes"),
            "color": WORK_COLOR,
            "className": "work-block done" if block.done else "work-block",
            "type": "작업",
            "is_fixed": False,
            "memo": "",
        })
    return events


def work_blocks_on(day):
    """대시보드용: 하루 동안의 작업 블록 목록."""
    blocks = WorkBlock.query.filter(
        WorkBlock.start_at >= datetime.combine(day, time.min),
        WorkBlock.start_at < datetime.combine(day + timedelta(days=1), time.min),
    ).order_by(WorkBlock.start_at).all()
    rows = []
    for block in blocks:
        assignment = db.session.get(Assignment, block.assignment_id)
        rows.append({
            "start": block.start_at,
            "end": block.end_at,
            "title": assignment.title if assignment else "",
            "assignment_id": block.assignment_id,
        })
    return rows


def format_range(start, end):
    return f"{start.month:02d}/{start.day:02d}({WEEKDAY_NAMES[start.weekday()]}) {start:%H:%M}–{end:%H:%M}"


def _allocate(slots, needs, used, day_cap):
    """칸을 앞에서부터 채운다. 같은 작업이 연속된 칸이면 하나의 블록으로 합친다."""
    placed = []
    index = 0
    for moment in slots:
        while index < len(needs) and needs[index][1] == 0:
            index += 1
        if index == len(needs):
            break
        day = moment.date()
        if used[day] >= day_cap:
            continue
        task = needs[index][0]
        used[day] += 1
        needs[index][1] -= 1
        if placed and placed[-1]["task"] is task and placed[-1]["end"] == moment:
            placed[-1]["end"] = moment + SLOT
        else:
            placed.append({"task": task, "start": moment, "end": moment + SLOT})
    return placed


def _reasons(assignment, setting, blocks, shortfall, preferred_blocks, slot_count, busy_count):
    due = assignment.due_at
    total = sum(int((b["end"] - b["start"]).total_seconds() // 60) for b in blocks)
    reasons = [
        f"마감 {due:%m/%d %H:%M}까지 빈 시간 {slot_count}칸(30분 단위)을 찾아 {total}분을 배치했습니다.",
        f"기존 일정 {busy_count}건과 수면 시간({setting.sleep_start}~{setting.sleep_end})은 제외했습니다.",
        f"하루 최대 작업 시간({setting.max_work_minutes}분)을 넘기지 않도록 했습니다.",
    ]
    if setting.preferred_time:
        if preferred_blocks:
            reasons.append(f"작업 선호 시간대({setting.preferred_time})를 먼저 채웠습니다.")
        else:
            reasons.append(f"선호 시간대({setting.preferred_time})에 빈 시간이 없어 다른 시간대를 사용했습니다.")

    by_task = {}
    for block in blocks:
        by_task.setdefault(block["task"].title, []).append(format_range(block["start"], block["end"]))
    for title, ranges in by_task.items():
        reasons.append(f"「{title}」은(는) {', '.join(ranges)}에 배치했습니다.")

    for item in shortfall:
        reasons.append(f"「{item['title']}」 {item['minutes']}분 부족: 우선순위를 조정하거나 마감을 늘려 보세요.")
    return reasons
