from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.database.models import Prediction
from app.schemas.history import StatsResponse


def get_stats(session: Session) -> StatsResponse:
    # PostgreSQL интерполирует квантили и возвращает NULL для пустой истории.
    duration = Prediction.duration_ms
    query = select(
        func.count(),
        func.avg(duration),
        func.percentile_cont(0.50).within_group(duration),
        func.percentile_cont(0.95).within_group(duration),
        func.percentile_cont(0.99).within_group(duration),
    )
    total, avg, p50, p95, p99 = session.execute(query).one()
    return StatsResponse(
        total_requests=total,
        avg_time_ms=avg,
        p50_ms=p50,
        p95_ms=p95,
        p99_ms=p99,
    )
