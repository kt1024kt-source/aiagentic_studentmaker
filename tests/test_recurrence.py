from datetime import date, datetime

from models import Schedule
from services.recurrence import expand_schedules


def make_fixed(**overrides):
    values = dict(
        id=1,
        title="자료구조",
        start_at=datetime(2026, 9, 1, 10, 0),
        end_at=datetime(2026, 9, 1, 11, 30),
        type="수업",
        is_fixed=True,
        repeat_weekdays="0,2",  # 월, 수
        repeat_start=date(2026, 9, 1),
        repeat_end=date(2026, 12, 18),
        exception_dates="",
        color="#000000",
        memo="",
    )
    values.update(overrides)
    return Schedule(**values)


def starts(events):
    return [event["start"] for event in events]


def test_fixed_schedule_repeats_on_selected_weekdays():
    # 2026-09-01은 화요일. 9/1~9/14 사이 월·수는 9/2, 9/7, 9/9, 9/14
    events = expand_schedules([make_fixed()], date(2026, 9, 1), date(2026, 9, 15))

    assert starts(events) == [
        "2026-09-02T10:00",
        "2026-09-07T10:00",
        "2026-09-09T10:00",
        "2026-09-14T10:00",
    ]


def test_fixed_schedule_respects_repeat_end():
    schedule = make_fixed(repeat_end=date(2026, 9, 8))
    events = expand_schedules([schedule], date(2026, 9, 1), date(2026, 9, 30))

    assert starts(events) == ["2026-09-02T10:00", "2026-09-07T10:00"]


def test_exception_date_is_skipped():
    schedule = make_fixed(exception_dates="2026-09-07")
    events = expand_schedules([schedule], date(2026, 9, 1), date(2026, 9, 15))

    assert "2026-09-07T10:00" not in starts(events)
    assert len(events) == 3


def test_one_off_schedule_only_shows_in_overlapping_range():
    one_off = Schedule(
        id=2,
        title="친구 약속",
        start_at=datetime(2026, 9, 5, 12, 0),
        end_at=datetime(2026, 9, 5, 13, 0),
        type="약속",
        is_fixed=False,
        repeat_weekdays="",
        exception_dates="",
        color="#000000",
        memo="",
    )

    assert expand_schedules([one_off], date(2026, 9, 1), date(2026, 9, 5)) == []
    assert starts(expand_schedules([one_off], date(2026, 9, 5), date(2026, 9, 6))) == ["2026-09-05T12:00"]
