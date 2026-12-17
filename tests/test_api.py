def fixed_payload(**overrides):
    payload = {
        "title": "자료구조",
        "type": "수업",
        "color": "#4f7cff",
        "is_fixed": True,
        "start": "2026-09-01T10:00",
        "end": "2026-09-01T11:30",
        "weekdays": [0],
        "repeat_start": "2026-09-01",
        "repeat_end": "2026-12-18",
        "memo": "",
    }
    payload.update(overrides)
    return payload


def test_pages_render(client):
    assert client.get("/schedule").status_code == 200
    assert client.get("/settings").status_code == 200
    assert client.get("/").status_code == 302


def test_create_fixed_schedule_and_see_it_in_day_range(client):
    res = client.post("/api/schedules", json=fixed_payload())
    assert res.status_code == 201

    events = client.get("/api/events?start=2026-09-07&end=2026-09-08").get_json()
    assert [e["title"] for e in events] == ["자료구조"]
    assert events[0]["start"] == "2026-09-07T10:00"


def test_end_before_start_is_rejected(client):
    res = client.post("/api/schedules", json=fixed_payload(end="2026-09-01T09:00"))
    assert res.status_code == 400
    assert "종료 시간" in res.get_json()["error"]


def test_fixed_schedule_requires_weekday(client):
    res = client.post("/api/schedules", json=fixed_payload(weekdays=[]))
    assert res.status_code == 400


def test_update_and_delete(client):
    created = client.post("/api/schedules", json=fixed_payload()).get_json()

    res = client.put(f"/api/schedules/{created['id']}", json=fixed_payload(title="자료구조 실습"))
    assert res.get_json()["title"] == "자료구조 실습"

    assert client.delete(f"/api/schedules/{created['id']}").status_code == 204
    assert client.get(f"/api/schedules/{created['id']}").status_code == 404


def test_events_requires_range(client):
    assert client.get("/api/events").status_code == 400


def test_sample_data_loads_timetable(client):
    client.post("/settings/sample")

    # 2026-09-08은 화요일: 카페 알바(화·목) 고정 일정이 있어야 한다
    events = client.get("/api/events?start=2026-09-08&end=2026-09-09").get_json()
    titles = {e["title"] for e in events}
    assert "카페 알바" in titles
    assert "자료구조" not in titles


def test_reset_clears_schedules(client):
    client.post("/settings/sample")
    client.post("/settings/reset")

    events = client.get("/api/events?start=2026-09-01&end=2026-12-31").get_json()
    assert events == []
