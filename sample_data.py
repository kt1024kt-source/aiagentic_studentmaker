from datetime import datetime, time, timedelta

from db import db, today_kst
from models import (
    Assignment,
    AssignmentTask,
    Exercise,
    Finance,
    Ingredient,
    Meal,
    MealIngredient,
    Schedule,
    UserSetting,
    WorkBlock,
)


def load_sample_data():
    """시연용 데이터. 기존 일정·과제·소비를 지우고 다시 넣는다. 마감과 소비 날짜는 오늘 기준이다."""
    setting = UserSetting.get()
    semester_start = setting.semester_start
    semester_end = setting.semester_end
    setting.monthly_budget = 300000

    MealIngredient.query.delete()
    Meal.query.delete()
    Ingredient.query.delete()
    Exercise.query.delete()
    Finance.query.delete()
    WorkBlock.query.delete()
    AssignmentTask.query.delete()
    Assignment.query.delete()
    Schedule.query.delete()

    today = today_kst()
    report = Assignment(
        subject="교양 글쓰기",
        title="장서평가 보고서",
        description="최근 읽은 책 한 권을 골라 2000자 이상으로 작성",
        due_at=datetime.combine(today + timedelta(days=2), time(18, 0)),
        priority="상",
    )
    report.tasks = [
        AssignmentTask(title="자료 조사", position=0, estimated_minutes=120, done=True),
        AssignmentTask(title="데이터 수집", position=1, estimated_minutes=90),
        AssignmentTask(title="보고서 초안 작성", position=2, estimated_minutes=180),
        AssignmentTask(title="결과 검토", position=3, estimated_minutes=60),
        AssignmentTask(title="최종 제출", position=4, estimated_minutes=30),
    ]
    project = Assignment(
        subject="프로그래밍",
        title="과제 2: 연결 리스트",
        description="단일 연결 리스트 구현과 테스트 작성",
        due_at=datetime.combine(today + timedelta(days=9), time(23, 59)),
        priority="중",
    )
    project.tasks = [
        AssignmentTask(title="설계", position=0, estimated_minutes=60, done=True),
        AssignmentTask(title="구현", position=1, estimated_minutes=180),
        AssignmentTask(title="테스트 작성", position=2, estimated_minutes=90),
    ]
    db.session.add_all([report, project])

    first = today.replace(day=1)
    db.session.add_all([
        Finance(date=first, type="수입", category="아르바이트", amount=240000, memo="카페 알바 월급"),
        Finance(date=first, type="지출", category="교통비", amount=2800, memo="버스"),
        Finance(date=first + timedelta(days=1), type="지출", category="식비", amount=12500, memo="학식"),
        Finance(date=first + timedelta(days=1), type="지출", category="문화생활", amount=15000, memo="영화"),
        Finance(date=first + timedelta(days=2), type="지출", category="쇼핑", amount=32000, memo="겨울 신발"),
        Finance(date=first + timedelta(days=2), type="지출", category="식비", amount=8900, memo="편의점"),
    ])

    db.session.add_all([
        _fixed("자료구조", "수업", [0], "10:00", "11:30", "#4f7cff", semester_start, semester_end),
        _fixed("경제학원론", "수업", [2], "13:00", "14:30", "#4f7cff", semester_start, semester_end),
        _fixed("영어회화", "수업", [4], "09:00", "10:30", "#4f7cff", semester_start, semester_end),
        _fixed("카페 알바", "알바", [1, 3], "18:00", "22:00", "#f59e0b", semester_start, semester_end),
        _fixed("동아리 모임", "동아리", [3], "19:00", "20:30", "#10b981", semester_start, semester_end),
        Schedule(
            title="중간고사 (자료구조)",
            start_at=datetime.combine(semester_start + timedelta(days=30), time(10, 0)),
            end_at=datetime.combine(semester_start + timedelta(days=30), time(12, 0)),
            type="시험",
            color="#ef4444",
            memo="범위: 1~6장",
        ),
        Schedule(
            title="친구 점심 약속",
            start_at=datetime.combine(semester_start + timedelta(days=5), time(12, 0)),
            end_at=datetime.combine(semester_start + timedelta(days=5), time(13, 30)),
            type="약속",
            color="#8b5cf6",
        ),
    ])
    ingredients = {
        "계란": Ingredient(name="계란", quantity=10, unit="개", expires_on=today + timedelta(days=5)),
        "두부": Ingredient(name="두부", quantity=1, unit="모", expires_on=today + timedelta(days=1)),
        "양파": Ingredient(name="양파", quantity=3, unit="개", expires_on=today + timedelta(days=20)),
        "우유": Ingredient(name="우유", quantity=1, unit="L", expires_on=today + timedelta(days=2)),
        "대파": Ingredient(name="대파", quantity=1, unit="단"),
    }
    db.session.add_all(ingredients.values())
    db.session.flush()  # 재료 id를 식사 연결에 쓰기 위해 먼저 저장

    db.session.add_all([
        Meal(date=today, meal_type="아침", menu="계란말이",
             links=[MealIngredient(ingredient_id=ingredients["계란"].id, amount=2)]),
        Meal(date=today, meal_type="점심", menu="학식 제육덮밥", eating_out=True),
        Meal(date=today, meal_type="저녁", menu="두부 김치찌개",
             links=[MealIngredient(ingredient_id=ingredients[name].id, amount=1) for name in ("두부", "양파", "대파")]),
        Meal(date=today - timedelta(days=1), meal_type="간식", menu="바나나 우유"),
    ])

    db.session.add_all([
        Exercise(date=today, name="요가", kind="기타", minutes=20, memo="스트레칭 위주"),
        Exercise(date=today - timedelta(days=1), name="러닝", kind="유산소", minutes=25, distance_km=3.0),
        Exercise(date=today - timedelta(days=3), name="스쿼트", kind="근력", minutes=30, sets=3, reps=15),
        Exercise(date=today - timedelta(days=4), name="벤치프레스", kind="근력", minutes=40,
                 sets=4, reps=8, weight_kg=40),
        Exercise(date=today - timedelta(days=6), name="러닝", kind="유산소", minutes=30, distance_km=4.0),
    ])
    db.session.commit()


def _fixed(title, schedule_type, weekdays, start, end, color, repeat_start, repeat_end):
    base = repeat_start
    return Schedule(
        title=title,
        start_at=datetime.combine(base, time.fromisoformat(start)),
        end_at=datetime.combine(base, time.fromisoformat(end)),
        type=schedule_type,
        is_fixed=True,
        repeat_weekdays=",".join(str(day) for day in weekdays),
        repeat_start=repeat_start,
        repeat_end=repeat_end,
        color=color,
    )
