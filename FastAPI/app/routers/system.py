from fastapi import APIRouter, Request, Response
from sqlalchemy import select
from sqlalchemy.exc import SQLAlchemyError

from app.database.models import Prediction
from app.dependencies import Database, Model
from app.schemas.prediction import HealthResponse, InfoResponse, PredictionRequest
from app.services.features import EXAMPLES, SWCS

router = APIRouter(tags=["Сервис"])


@router.get("/info", summary="Описание модели, метрики и учебные примеры")
def info(classifier: Model) -> InfoResponse:
    return InfoResponse(
        description=(
            "Предварительная классификация учебных примеров Solidity. "
            "Оценки модели не подтверждают наличие или отсутствие уязвимостей."
        ),
        model=classifier.info,
        classes=[f"SWC-{swc}" for swc in SWCS],
        examples=[PredictionRequest(source_code=code) for code in EXAMPLES.values()],
    )


@router.get(
    "/health",
    summary="Проверить готовность модели и базы данных",
    responses={503: {"model": HealthResponse, "description": "Сервис пока недоступен"}},
)
def health(request: Request, response: Response, session: Database) -> HealthResponse:
    model_ready = request.app.state.classifier is not None
    try:
        # Проверяем наличие таблицы после миграций, даже когда в ней нет строк.
        session.execute(select(Prediction.id).limit(1))
        database_ready = True
    except SQLAlchemyError:
        database_ready = False
    if not (model_ready and database_ready):
        response.status_code = 503
    return HealthResponse(model_ready=model_ready, database_ready=database_ready)
