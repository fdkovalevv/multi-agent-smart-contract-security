from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, HTTPException, Query

from app.database import repository
from app.dependencies import Database
from app.schemas.auth import ErrorResponse
from app.schemas.history import DeleteResponse, HistoryResponse, StatsResponse
from app.schemas.prediction import PredictionResponse
from app.services.statistics import get_stats

router = APIRouter(tags=["История и статистика"])


@router.get("/history", summary="Показать последние прогнозы")
def history(
    session: Database,
    limit: Annotated[int, Query(ge=1, le=100)] = 10,
    offset: Annotated[int, Query(ge=0)] = 0,
    detected: Annotated[
        bool | None, Query(description="Хотя бы одна оценка достигла порога")
    ] = None,
) -> HistoryResponse:
    """Записи идут от новых к старым. total учитывает фильтр до пагинации."""
    rows, total = repository.list_predictions(session, limit, offset, detected)
    return HistoryResponse(
        items=[PredictionResponse.model_validate(row) for row in rows],
        total=total,
        limit=limit,
        offset=offset,
    )


@router.get(
    "/history/{id}",
    summary="Найти прогноз по идентификатору",
    responses={404: {"model": ErrorResponse, "description": "Прогноз отсутствует"}},
)
def details(id: UUID, session: Database) -> PredictionResponse:
    row = repository.get_prediction(session, id)
    if row is None:
        raise HTTPException(status_code=404, detail="Прогноз не найден")
    return PredictionResponse.model_validate(row)


@router.delete("/history", summary="Удалить все прогнозы демопользователя")
def clear_history(session: Database) -> DeleteResponse:
    """После удаления статистика тоже обнуляется."""
    return DeleteResponse(deleted_count=repository.clear_history(session))


@router.get("/stats", summary="Получить статистику по сохранённым прогнозам")
def stats(session: Database) -> StatsResponse:
    """Среднее и процентили времени подготовки признаков и прогноза в мс.

    Запись в БД и передача по сети в замер не входят. При пустой истории время равно null.
    """
    return get_stats(session)
