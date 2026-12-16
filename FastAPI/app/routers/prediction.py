from typing import Annotated

from fastapi import APIRouter, Body, HTTPException
from fastapi.openapi.models import Example

from app.database.repository import save_prediction
from app.dependencies import Database, Model
from app.schemas.auth import ErrorResponse
from app.schemas.prediction import PredictionRequest, PredictionResponse
from app.services.features import EXAMPLES, UnsupportedExample

router = APIRouter(tags=["Прогноз"])
examples = {
    name: Example(summary=name, value={"source_code": code}) for name, code in EXAMPLES.items()
}


@router.post(
    "/forward",
    summary="Получить оценки для восьми классов SWC",
    responses={400: {"model": ErrorResponse, "description": "Неизвестный учебный пример"}},
)
def forward(
    body: Annotated[PredictionRequest, Body(openapi_examples=examples)],
    classifier: Model,
    session: Database,
) -> PredictionResponse:
    """Выберите Counter, Sum или Score. Можно менять отступы и переносы строк.

    Флаг detected показывает, достигла ли оценка порога. Это учебный прогноз.
    """
    try:
        prediction = classifier.predict(body.source_code)
    except UnsupportedExample as error:
        raise HTTPException(status_code=400, detail=str(error)) from error
    return PredictionResponse.model_validate(save_prediction(session, prediction))
