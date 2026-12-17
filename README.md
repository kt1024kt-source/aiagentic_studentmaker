# 대학생 메이커 AI

대학생의 일정, 과제, 소비, 식단, 운동을 한곳에서 관리하고 AI가 계획을 돕는 개인용 웹 앱입니다.
기획서는 `../notion_PRD_MAKER.md`를 참고하세요.

## 주요 기능

- **일정**: 일회성·요일 반복 일정, 월간·주간·일간 보기, 겹침 경고
- **과제**: 체크리스트, 진행률, 마감 표시, 공지 텍스트·이미지·PDF로 등록 (AI)
- **작업 배치**: 빈 시간을 계산해 과제 작업 블록 추천
- **소비**: 수입·지출, 예산, 카테고리 차트, 은행 CSV 가져오기
- **식단**: 재료 유통기한, 식사 기록, 메뉴 추천 (AI)
- **운동**: 운동 기록, 주간 요약, 주간 목표
- **AI 매니저**: 대화형 도구 호출, AI TODAY 요약
- **대시보드**: 즐겨찾기, 날씨(부산대 부근)

AI 기능은 `GOOGLE_API_KEY`가 없으면 꺼지고, 나머지 기능은 그대로 동작합니다.

## 접속 안내 (과제 제출용)

- 접속 주소: https://maker-app-five.vercel.app
- 접속하면 로그인 화면이 나옵니다. 비밀번호는 이 문서에 적지 않고 별도로 전달합니다.
- 로그인 후 상단 메뉴(사이드바)에서 대시보드, 일정, 과제, 소비, 식단, 운동, AI 매니저, 설정 화면을 볼 수 있습니다.
- 샘플 데이터는 **설정 → 샘플 데이터 불러오기**로 넣을 수 있습니다.
- 로컬에서 직접 실행하려면 아래 「로컬 실행」을 참고하세요.

## 로컬 실행

프로젝트 상위 폴더(`maker`)의 `.venv`를 사용합니다.

```powershell
cd C:\Claude\maker\maker_app
..\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
..\.venv\Scripts\python.exe -m flask --app app:create_app run --port 5001 --debug
```

브라우저에서 http://127.0.0.1:5001 에 접속합니다. 5000번 포트는 다른 프로젝트가 쓰고 있을 수 있어 5001을 권장합니다.

처음 실행한 뒤 **설정 → 샘플 데이터 불러오기**를 누르면 예시 데이터가 들어갑니다.

## 환경변수 (`.env`)

`maker_app/.env` 파일에 다음 값을 둡니다. 이 파일은 Git에 올라가지 않습니다.

| 변수 | 필수 | 설명 |
| --- | --- | --- |
| `SECRET_KEY` | 권장 | 세션 서명 키. 운영에서는 반드시 바꿉니다 |
| `APP_PASSWORD` | 운영 권장 | 로그인 비밀번호. 비우면 로그인 없이 접근됩니다 |
| `DATABASE_URL` | 운영 필수 | PostgreSQL 주소. 비우면 로컬 SQLite(`instance/maker.db`)를 씁니다 |
| `GOOGLE_API_KEY` | 선택 | Gemini API 키. 없으면 AI 기능이 꺼집니다 |

## 테스트

```powershell
cd C:\Claude\maker\maker_app
..\.venv\Scripts\python.exe -m pytest
```

## 배포 (Vercel)

- 운영 주소: https://maker-app-five.vercel.app
- 저장소: https://github.com/kt1024kt-source/aiagentic_studentmaker (`maker_app` 폴더 기준)
- DB: Vercel Marketplace의 Neon PostgreSQL (`DATABASE_URL` 자동 등록)
- 환경변수: Vercel 프로젝트(`maker-app`)에 `SECRET_KEY`, `APP_PASSWORD`, `GOOGLE_API_KEY`, `DATABASE_URL`을 등록

```powershell
vercel deploy --prod --yes
```

배포 전에 `vercel link`로 프로젝트가 연결되어 있는지 확인하세요.

## 보안 메모

- 로그인은 1인용 비밀번호 방식입니다. 여러 사용자의 데이터를 분리하지 않습니다.
- 비밀번호 `APP_PASSWORD`는 DB가 아니라 환경변수에만 저장합니다.
- `/api/*`는 로그인하지 않으면 401을 반환합니다.
- 로그인 후 쿠키는 HttpOnly이며, 운영(HTTPS)에서는 Secure 플래그가 붙습니다.

## 프로젝트 구조

```
app.py              Flask 앱 팩토리, 실행 진입점, DB 컬럼 보정
auth.py             비밀번호 보호 (before_request 훅)
db.py               SQLAlchemy 인스턴스, KST 시간 유틸
models/             테이블 모델 (일정, 과제, 소비, 식단, 운동, 설정 등)
services/           도메인 로직 (빈 시간, 작업 배치, 소비 집계, 날씨 등)
ai/                 Gemini 연동, 도구, 요약 생성
routes/             화면 라우트(pages.py), JSON API(api.py), 로그인(auth.py)
templates/          화면 템플릿
static/             CSS, JavaScript
tests/              pytest
sample_data.py      샘플 데이터
```
