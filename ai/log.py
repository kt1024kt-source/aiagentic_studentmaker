from db import db
from models import AILog


def write_log(request_type, input_summary, result, approved=None):
    """AI 요청·결과·승인 여부를 남긴다. 긴 내용은 잘라서 저장한다."""
    db.session.add(AILog(
        request_type=request_type,
        input_summary=input_summary[:500],
        result=result[:4000],
        approved=approved,
    ))
    db.session.commit()
