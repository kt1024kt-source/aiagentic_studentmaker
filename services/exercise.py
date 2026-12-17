from collections import defaultdict
from datetime import date, datetime, time, timedelta

from db import db
from models import EXERCISE_KINDS, Exercise, Schedule, UserSetting
from services.free_slots import SLOT, free_slot_starts
from services.planner import busy_intervals

MAX_MINUTES = 1440
PLAN_MINUTES = 60
PLAN_TITLE = "운동 예정"


def parse_week(value=None, today=None):
    """YYYY-MM-DD 한 날짜가 속한 주를 고른다. 없으면 오늘."""
    if not value:
        return today
    try:
        return date.fromisoformat(value)
    except ValueError:
        raise ValueError("날짜 형식은 YYYY-MM-DD 여야 합니다.")


def week_start(day):
    return day - timedelta(days=day.weekday())


def _optional_number(value, cast, low, high, label):
    if value in (None, ""):
        return None
    try:
        number = cast(value)
    except (TypeError, ValueError):
        raise ValueError(f"{label}은(는) 숫자로 입력해 주세요.")
    if number < low or number > high:
        raise ValueError(f"{label}은(는) {low}~{high:,} 사이여야 합니다.")
    return number


def parse_exercise_form(data):
    if not isinstance(data, dict):
        raise ValueError("요청 본문이 올바르지 않습니다.")

    try:
        exercise_date = date.fromisoformat(data.get("date") or "")
    except ValueError:
        raise ValueError("날짜 형식이 올바르지 않습니다.")

    name = str(data.get("name") or "").strip()[:50]
    if not name:
        raise ValueError("운동 이름을 입력해 주세요.")

    kind = data.get("kind") or "기타"
    if kind not in EXERCISE_KINDS:
        raise ValueError("운동 유형이 올바르지 않습니다.")

    minutes = _optional_number(data.get("minutes"), int, 1, MAX_MINUTES, "운동 시간(분)")
    if minutes is None:
        raise ValueError("운동 시간을 입력해 주세요.")

    return {
        "date": exercise_date,
        "name": name,
        "kind": kind,
        "minutes": minutes,
        "sets": _optional_number(data.get("sets"), int, 0, 1000, "세트 수"),
        "reps": _optional_number(data.get("reps"), int, 0, 1000, "반복 수"),
        "weight_kg": _optional_number(data.get("weight_kg"), float, 0, 1000, "중량"),
        "distance_km": _optional_number(data.get("distance_km"), float, 0, 1000, "거리"),
        "memo": str(data.get("memo") or "").strip()[:200],
    }


def week_summary(day):
    start = week_start(day)
    end = start + timedelta(days=6)
    rows = Exercise.query.filter(Exercise.date >= start, Exercise.date <= end).all()

    by_day = [0] * 7
    by_kind = defaultdict(int)
    for row in rows:
        by_day[(row.date - start).days] += row.minutes
        by_kind[row.kind] += row.minutes

    return {
        "week_start": start.isoformat(),
        "week_end": end.isoformat(),
        "sessions": len(rows),
        "total_minutes": sum(by_day),
        "by_day": by_day,
        "by_kind": dict(by_kind),
    }


def trend(day, weeks=8, top=5):
    """운동 이름별 주간 분(分) 추이. 기준 주를 포함해 최근 weeks주."""
    last = week_start(day)
    first = last - timedelta(weeks=weeks - 1)
    labels = [(first + timedelta(weeks=i)).strftime("%m/%d") for i in range(weeks)]

    rows = Exercise.query.filter(Exercise.date >= first, Exercise.date <= last + timedelta(days=6)).all()
    totals = defaultdict(lambda: [0] * weeks)
    for row in rows:
        index = (week_start(row.date) - first).days // 7
        totals[row.name][index] += row.minutes

    ranked = sorted(totals.items(), key=lambda item: sum(item[1]), reverse=True)[:top]
    return {"labels": labels, "series": [{"name": name, "minutes": values} for name, values in ranked]}


def exercises_between(start, end):
    return (
        Exercise.query.filter(Exercise.date >= start, Exercise.date <= end)
        .order_by(Exercise.date.desc(), Exercise.id.desc())
        .all()
    )


def recommend_exercise_blocks(now, goal):
    """이번 주 목표 횟수까지 남은 만큼, 빈 시간에 하루 한 번씩 운동 시간을 제안한다. 저장하지 않는다."""
    today = now.date()
    end_of_week = week_start(today) + timedelta(days=6)
    done = week_summary(today)["sessions"]
    remaining = max(goal - done, 0)
    result = {"goal": goal, "done": done, "remaining": remaining, "blocks": []}
    if remaining == 0 or now.date() > end_of_week:
        return result

    window_end = datetime.combine(end_of_week + timedelta(days=1), time.min)
    setting = UserSetting.get()
    busy = busy_intervals(now, window_end)
    free = set(free_slot_starts(now, window_end, busy, setting.sleep_start, setting.sleep_end))

    used_days = set()
    for slot in sorted(free):
        if len(result["blocks"]) >= remaining:
            break
        if slot.date() in used_days or slot + SLOT not in free:
            continue
        end = slot + timedelta(minutes=PLAN_MINUTES)
        if not all(slot + SLOT * i in free for i in range(PLAN_MINUTES // 30)):
            continue
        used_days.add(slot.date())
        result["blocks"].append({
            "start": slot.isoformat(timespec="minutes"),
            "end": end.isoformat(timespec="minutes"),
            "minutes": PLAN_MINUTES,
            "label": f"{slot:%m/%d(%a)} {slot:%H:%M}–{end:%H:%M}",
        })
    return result


def apply_exercise_plan(blocks, now):
    """고른 운동 시간을 일정으로 등록한다. 지금 이후이고 다른 일정과 겹치지 않을 때만 저장한다."""
    end_of_week = week_start(now.date()) + timedelta(days=6)
    busy = busy_intervals(now, datetime.combine(end_of_week + timedelta(days=1), time.min))
    accepted = []
    for item in blocks:
        start, end = item["start"], item["end"]
        if end <= start or start < now:
            raise ValueError("운동 시간이 현재 시각 이후여야 합니다.")
        if any(start < busy_end and busy_start < end for busy_start, busy_end in busy + accepted):
            raise ValueError("다른 일정과 겹칩니다. 운동 추천을 다시 받아 주세요.")
        accepted.append((start, end))

    for start, end in accepted:
        db.session.add(Schedule(
            title=PLAN_TITLE,
            start_at=start,
            end_at=end,
            type="기타",
            color="#10b981",
            memo="주간 운동 목표에 맞춘 추천 시간",
        ))
    return len(accepted)
