from datetime import timedelta

SLOT = timedelta(minutes=30)
SLOT_MINUTES = 30

# 작업 선호 시간대 → 시작(시), 끝(시, 미포함)
PREFERRED_WINDOWS = {"오전": (6, 12), "오후": (12, 18), "저녁": (18, 23)}


def ceil_to_slot(moment):
    """30분 칸의 경계로 올림한다."""
    floor = moment.replace(minute=(moment.minute // 30) * 30, second=0, microsecond=0)
    if floor < moment:
        floor += SLOT
    return floor


def free_slot_starts(start, end, busy, sleep_start, sleep_end):
    """start 이후 end 이전의 30분 칸 중, 바쁜 시간·수면 시간과 겹치지 않는 칸의 시작 시각 목록."""
    slots = []
    moment = ceil_to_slot(start)
    while moment + SLOT <= end:
        if not in_sleep(moment, sleep_start, sleep_end) and not overlaps(moment, moment + SLOT, busy):
            slots.append(moment)
        moment += SLOT
    return slots


def in_sleep(moment, sleep_start, sleep_end):
    """수면 시간은 자정을 넘길 수 있다 (예: 23:00~07:00)."""
    begin = _minutes_of(sleep_start)
    finish = _minutes_of(sleep_end)
    current = moment.hour * 60 + moment.minute
    if begin == finish:
        return False
    if begin < finish:
        return begin <= current < finish
    return current >= begin or current < finish


def in_preferred_window(moment, preferred):
    if not preferred:
        return True
    first, last = PREFERRED_WINDOWS[preferred]
    return first <= moment.hour < last


def overlaps(start, end, busy):
    return any(start < busy_end and busy_start < end for busy_start, busy_end in busy)


def slots_for_minutes(minutes):
    """예상 소요시간을 30분 칸 개수로 올림한다. 0분이면 0칸."""
    return -(-minutes // SLOT_MINUTES)


def _minutes_of(hhmm):
    hour, minute = hhmm.split(":")
    return int(hour) * 60 + int(minute)
