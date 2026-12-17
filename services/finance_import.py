import csv
import io
import re
from datetime import date

MAX_BYTES = 2 * 1024 * 1024
MAX_ROWS = 2000

DATE_HEADERS = ["거래일시", "거래일자", "거래일", "날짜", "일자", "date"]
MEMO_HEADERS = ["적요", "거래내용", "내용", "받는분", "메모", "memo", "description"]
AMOUNT_HEADERS = ["거래금액", "금액", "amount"]
INCOME_HEADERS = ["입금액", "입금", "deposit"]
EXPENSE_HEADERS = ["출금액", "출금", "withdrawal"]
TYPE_HEADERS = ["거래구분", "구분", "유형", "입출금"]

# 적요에 들어 있는 단어로 카테고리를 짐작한다. 맞지 않으면 "기타".
EXPENSE_KEYWORDS = [
    ("식비", ["식당", "카페", "스타벅스", "이디야", "편의점", "마트", "배달", "치킨", "피자", "커피", "분식", "맥도날드", "푸드"]),
    ("교통비", ["버스", "지하철", "택시", "교통", "주유", "티머니", "코레일"]),
    ("문화생활", ["영화", "게임", "넷플릭스", "노래", "공연", "서점"]),
    ("쇼핑", ["쿠팡", "무신사", "올리브", "다이소", "백화점", "쇼핑"]),
    ("교육", ["학원", "교재", "강의", "인강", "도서"]),
]


def read_upload(storage):
    raw = storage.read(MAX_BYTES + 1)
    if len(raw) > MAX_BYTES:
        raise ValueError("파일은 2MB 이하만 가져올 수 있습니다.")
    try:
        return raw.decode("utf-8-sig")
    except UnicodeDecodeError:
        try:
            return raw.decode("cp949")
        except UnicodeDecodeError:
            raise ValueError("CSV 인코딩을 읽을 수 없습니다. UTF-8 또는 CP949로 저장해 주세요.")


def parse_bank_csv(text):
    """은행 거래내역 CSV를 소비 거래 목록으로 바꾼다. 저장은 하지 않는다."""
    rows = list(csv.reader(io.StringIO(text)))
    header_index, columns = _find_header(rows)
    if columns is None:
        raise ValueError("날짜와 금액 열을 찾지 못했습니다. 은행 거래내역 CSV인지 확인해 주세요.")

    results = []
    for row in rows[header_index + 1:]:
        if len(results) >= MAX_ROWS:
            break
        entry = _row_to_entry(row, columns)
        if entry:
            results.append(entry)
    return results


def _find_header(rows):
    for index, row in enumerate(rows[:30]):
        names = [cell.strip() for cell in row]
        columns = {
            "date": _column(names, DATE_HEADERS),
            "memo": _column(names, MEMO_HEADERS),
            "amount": _column(names, AMOUNT_HEADERS),
            "income": _column(names, INCOME_HEADERS),
            "expense": _column(names, EXPENSE_HEADERS),
            "type": _column(names, TYPE_HEADERS),
        }
        has_amount = columns["amount"] is not None or columns["income"] is not None or columns["expense"] is not None
        if columns["date"] is not None and has_amount:
            return index, columns
    return -1, None


def _column(names, candidates):
    for candidate in candidates:
        for position, name in enumerate(names):
            if name.lower() == candidate.lower():
                return position
    return None


def _row_to_entry(row, columns):
    def cell(key):
        position = columns.get(key)
        if position is None or position >= len(row):
            return ""
        return row[position].strip()

    entry_date = _parse_date(cell("date"))
    if entry_date is None:
        return None

    income = _amount(cell("income"))
    expense = _amount(cell("expense"))
    if income or expense:
        entry_type, amount = ("수입", income) if income else ("지출", expense)
    else:
        raw_amount = cell("amount")
        amount = _amount(raw_amount)
        if not amount:
            return None
        kind = cell("type")
        if kind:
            entry_type = "수입" if any(word in kind for word in ("입금", "수입")) else "지출"
        else:
            entry_type = "지출" if raw_amount.strip().startswith("-") else "수입"

    memo = cell("memo")[:200]
    return {
        "date": entry_date.isoformat(),
        "type": entry_type,
        "category": _guess_category(entry_type, memo),
        "amount": amount,
        "memo": memo,
    }


def _parse_date(value):
    match = re.search(r"(\d{4})[-./]?(\d{2})[-./]?(\d{2})", value or "")
    if not match:
        return None
    try:
        return date(int(match.group(1)), int(match.group(2)), int(match.group(3)))
    except ValueError:
        return None


def _amount(value):
    digits = re.sub(r"[^\d]", "", value or "")
    return int(digits) if digits else 0


def _guess_category(entry_type, memo):
    if entry_type == "수입":
        return "기타"
    for category, words in EXPENSE_KEYWORDS:
        if any(word in memo for word in words):
            return category
    return "기타"
