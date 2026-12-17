from datetime import date, datetime, time, timedelta


def expand_schedules(schedules, range_start, range_end):
    """range_start 이상 range_end 미만 기간에 실제로 일어나는 일정을 펼쳐 반환한다."""
    events = []
    for schedule in schedules:
        if schedule.is_fixed:
            events.extend(_expand_fixed(schedule, range_start, range_end))
        elif schedule.start_at < _midnight(range_end) and schedule.end_at >= _midnight(range_start):
            events.append(_occurrence(schedule, schedule.start_at, schedule.end_at))
    return sorted(events, key=lambda event: event["start"])


def _expand_fixed(schedule, range_start, range_end):
    weekdays = schedule.weekday_list()
    if not weekdays:
        return []

    first = max(range_start, schedule.repeat_start or range_start)
    last = min(range_end - timedelta(days=1), schedule.repeat_end or range_end)
    excluded = schedule.exception_set()

    events = []
    day = first
    while day <= last:
        if day.weekday() in weekdays and day.isoformat() not in excluded:
            start = datetime.combine(day, schedule.start_at.time())
            end = datetime.combine(day, schedule.end_at.time())
            events.append(_occurrence(schedule, start, end))
        day += timedelta(days=1)
    return events


def _occurrence(schedule, start, end):
    return {
        "id": f"{schedule.id}-{start.date().isoformat()}",
        "kind": "schedule",
        "schedule_id": schedule.id,
        "title": schedule.title,
        "start": start.isoformat(timespec="minutes"),
        "end": end.isoformat(timespec="minutes"),
        "color": schedule.color,
        "type": schedule.type,
        "is_fixed": schedule.is_fixed,
        "memo": schedule.memo,
    }


def _midnight(day: date):
    return datetime.combine(day, time.min)
