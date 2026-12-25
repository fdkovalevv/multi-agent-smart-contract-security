from pydantic import BaseModel

from app.schemas.prediction import PredictionResponse


class HistoryResponse(BaseModel):
    items: list[PredictionResponse]
    total: int
    limit: int
    offset: int


class DeleteResponse(BaseModel):
    deleted_count: int


class StatsResponse(BaseModel):
    total_requests: int
    avg_time_ms: float | None
    p50_ms: float | None
    p95_ms: float | None
    p99_ms: float | None
