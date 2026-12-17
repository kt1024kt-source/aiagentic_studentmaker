# 대학생 메이커 AI 작업 로그

마지막 갱신: 2026-12-18

---

## 0. 한눈에 보기

| 항목 | 내용 |
| --- | --- |
| 기획서 | `notion_PRD_MAKER.md` (세부기획서 v0.4) |
| 앱 위치 | `C:\Claude\maker\maker_app\` (GitHub 저장소 루트) |
| 가상환경 | `C:\Claude\maker\.venv` (Python 3.11.9) |
| 테스트 | `python -m pytest` → **152 passed** |
| 로컬 실행 | http://127.0.0.1:5001 (5000은 다른 프로젝트가 사용) |
| 운영 주소 | https://maker-app-five.vercel.app |
| GitHub | https://github.com/kt1024kt-source/aiagentic_studentmaker (public, `maker_app` 기준) |
| 배포 | Vercel 프로젝트 `maker-app`, Neon PostgreSQL |
| 접근 제한 | 1인 비밀번호 (`APP_PASSWORD`), 접속 안내는 README에 기재 |
| 최신 커밋 | `log.md` 커밋 (이 문서가 포함된 커밋) |

---

## 1. 진행 상황

| 단계 | 범위 | 상태 |
| --- | --- | --- |
| M1 기반 | 설정, 일정 CRUD, 고정 일정, 월간·주간·일간 보기, 샘플 데이터 | 완료 |
| M2 과제 | 과제 CRUD, 체크리스트, 진행률, 캘린더 마감 표시, 대시보드 | 완료 |
| M3 대표 AI | 빈 시간 계산, 작업 배치, 공지 분석, 계획 설명, 겹침 대안 | 완료 (키 없으면 규칙 기반) |
| M4 Agent | AI 대화 패널, 도구 8개, 제안 카드, AI TODAY | 완료 |
| M5 소비 | 수입·지출, 월 합계, 차트, 예산, CSV 가져오기 | 완료 |
| M6 식단·운동 | 재료, 식사, 메뉴 추천, 운동 기록, 주간 요약, 목표 | 완료 |
| 보완 | PRD P1 누락분, P3 항목, 대시보드 개선, 날씨 | 완료 |
| M7 배포 | GitHub, Vercel, Neon PostgreSQL, 1인 비밀번호 보호 | 완료 (사용자별 데이터 분리는 제외) |
| 디자인 | 기본 스타일 | 현황 유지로 결정 |
| 문서 | README, INTRO.md, 결과보고서(docx), 이 로그 | 완료 |

---

## 2. 작업 이력 (2026-12-18 배포 및 이후)

### 2.1 코드 준비 (배포용)
- `app.py`에 모듈 수준 `app` 노출 (Vercel 진입점).
- `DATABASE_URL`이 있으면 PostgreSQL 사용 (`postgres://`를 `postgresql+psycopg2://`로 보정). 없으면 로컬 SQLite.
- Vercel은 읽기 전용이라 `instance` 폴더 생성은 로컬 SQLite일 때만 수행.
- `psycopg2-binary` 추가 (커밋 `938953f`).

### 2.2 Git과 GitHub
- `maker_app`을 저장소 루트로 초기화 (브랜치 `main`).
- 커밋 사용자는 GitHub noreply 주소로 저장소 로컬 설정 (전역 설정은 변경하지 않음).
- `.gitignore`로 `.env`, `instance/`, `.venv/`, `__pycache__/` 제외. 이후 `.vercel`, `.env*` 추가 (`b81ee73`).

### 2.3 Vercel과 Neon
- Vercel CLI 설치 후 계정 로그인, 프로젝트 `maker-app` 생성 및 GitHub 저장소 연결.
- Neon(`maker-db`)을 Marketplace에서 설치 (약관 수락 후). `DATABASE_URL` 자동 등록.
- 환경변수 `SECRET_KEY`, `GOOGLE_API_KEY`, `APP_PASSWORD`를 Production과 Preview에 등록. 값은 `.env`에서 읽어 등록했고 화면에 출력하지 않음.
- 운영 배포: `vercel deploy --prod --yes`.

### 2.4 접근 설정
- 처음 걸려 있던 Vercel SSO 보호를 해제.
- 자동 생성된 Automation 우회 시크릿(1개)을 삭제.
- 공개 접근 확인 완료.

### 2.5 1인 비밀번호 보호
- 비밀번호는 환경변수 `APP_PASSWORD`에만 저장 (DB 미사용). 비어 있으면 보호를 끔.
- 구현: `auth.py` (before_request 훅), `routes/auth.py` (로그인·로그아웃, `next`는 같은 사이트 상대 경로만 허용), `templates/login.html`.
- 보호 범위: 모든 페이지와 `/api/*`. `/api/*`는 미로그인 시 401.
- 쿠키: HttpOnly, SameSite=Lax, 운영에서 Secure, 유효 14일.
- 테스트 `tests/test_auth.py` 9개 추가 (커밋 `86f6880`).
- 로컬 `.env`의 `APP_PASSWORD`가 기존 테스트를 막아 78개가 실패함. `tests/conftest.py`에서 기본값으로 보호를 끄도록 수정 (커밋 `9c2bf63`).
- 운영 확인: 미로그인 `/api/events` 401, 로그인 POST 302, 같은 세션으로 `/dashboard` 200.
- 비밀번호는 과제 제출용으로 `1234`를 설정. 공개 저장소이므로 누구나 볼 수 있음. 변경은 `APP_PASSWORD` 수정 후 재배포.

### 2.6 문서
- README 갱신 (`8479a9f`): 기능, 환경변수 표, 로그인, 배포, 구조.
- 접속 안내 추가 (`692be65`, `c62a6fe`): 접속 주소, 비밀번호, 샘플 데이터 위치.
- 소개 문서 `INTRO.md` 추가 (`2be4781`).
- 결과보고서 `202206199_김인서_ 대학생메이커_ 결과보고서.docx`를 `C:\Claude\maker`에 생성 (Git 저장소 밖). 생성 스크립트는 삭제.

### 2.7 테스트 수정 (커밋 `9c2bf63`)
- 보고서 작성 전 테스트 실행에서 78개 실패 확인 후 원인(로컬 `APP_PASSWORD`) 수정.
- 수정 후 152개 모두 통과.

---

## 3. 주요 판단과 변경 사항

- PRD에 없던 `routes/` 추가 (페이지와 JSON API 분리).
- 과제 상태와 진행률은 저장하지 않고 계산.
- AI는 설명, 추출, 제안까지만 담당. 계산과 저장 결정은 코드와 사용자가 함.
- 학교 LMS(PLATO) 연동은 하지 않음. 즐겨찾기로 링크만 제공.
- 접근 제한은 사용자별 데이터 분리 대신 1인 비밀번호를 선택 (분리 추정 15~20시간 대비 약 2~3시간).
- 디자인은 현황 유지로 결정.
- 저장소에는 `maker_app`만 포함. 상위 `maker` 폴더의 `.venv`, 기획서, 이 로그는 원래 저장소 밖이었으며, 이 로그는 최신화 후 `maker_app`에 함께 올림.

---

## 4. 확인하지 못한 것과 한계

- 브라우저에서 직접 확인하지 않은 기능: 패널 대화, 제안 카드 반영, 차트 세부 동작, CSV 가져오기, 즐겨찾기 화살표 등. 테스트와 서버 응답으로만 확인.
- AI 답변과 메뉴 추천 품질은 측정하지 않음.
- 사용자별 데이터 분리 없음. 비밀번호 1234는 공개 주소에서 추측될 수 있음.
- 결과보고서는 Word에서 열어 깨짐 여부를 사용자가 직접 확인해야 함.

---

## 5. 다음 단계 (제안)

1. 결과보고서 최종 확인 (학번, 이름, 개발 기간 입력값 확인).
2. 제출 후 필요하면 `APP_PASSWORD` 변경 및 재배포.
3. 필요 시 사용자별 데이터 분리 (추정 15~20시간).
4. 브라우저 점검 (4장의 미확인 기능).
