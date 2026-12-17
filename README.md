# 대학생 메이커 AI

PRD(`../notion_PRD_MAKER.md`) 기준 구현. 현재 **M1 (기반)** 완료 범위:

- 설정 (이름·학과·수면·작업 시간·예산·학기 기간)
- 일정 등록·수정·삭제 (일회성 / 요일 반복 고정 일정)
- 월간·일간 보기 (FullCalendar)
- 샘플 데이터 불러오기 / 일정 초기화

## 실행

```bash
# 가상환경은 ../.venv 를 사용
..\.venv\Scripts\activate
pip install -r requirements-dev.txt
python app.py
```

브라우저에서 http://127.0.0.1:5000 접속 → 설정에서 「샘플 데이터 불러오기」.

## 테스트

```bash
python -m pytest
```

## 구조

```
app.py            Flask 앱 팩토리
db.py             SQLAlchemy 인스턴스, KST 시간 유틸
models/           테이블 모델 (Schedule, UserSetting)
services/         고정 일정 펼치기 (recurrence.py)
routes/           화면 라우트(pages.py), JSON API(api.py)
sample_data.py    시연용 데이터
templates/ static/ 화면
tests/            pytest
```

PRD 8.2의 `auth.py`, `ai/`, `planner.py` 등은 해당 마일스톤(M3, M4, M7)에서 추가한다.
