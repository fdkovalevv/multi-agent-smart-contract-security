from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import Depends, FastAPI, Request
from fastapi.responses import JSONResponse
from sqlalchemy.exc import SQLAlchemyError

from app.config import get_settings
from app.database.session import get_engine
from app.dependencies import require_user
from app.routers import auth, history, prediction, system
from app.schemas.auth import ErrorResponse
from app.services.prediction import Classifier


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    # Проверяем настройки и загружаем все восемь моделей один раз на процесс.
    get_settings()
    app.state.classifier = Classifier()
    try:
        yield
    finally:
        app.state.classifier = None
        get_engine().dispose()


app = FastAPI(
    title="Учебная классификация Solidity",
    version="1.0.0",
    description=(
        "Чекпойнт 4. Нажмите Authorize и введите логин и пароль из .env. "
        "В POST /forward выберите один из трёх примеров. "
        "История хранит оценки и хеш исходного текста. JWT действует 30 минут."
    ),
    lifespan=lifespan,
)


@app.exception_handler(SQLAlchemyError)
async def database_error(request: Request, error: SQLAlchemyError) -> JSONResponse:
    # Ошибки SQL могут содержать параметры запроса, поэтому клиент видит краткий ответ.
    return JSONResponse(status_code=503, content={"detail": "Ошибка обращения к базе данных"})


app.include_router(system.router)
app.include_router(auth.router)
for router in (prediction.router, history.router):
    app.include_router(
        router,
        dependencies=[Depends(require_user)],
        responses={
            401: {"model": ErrorResponse, "description": "Требуется действующий JWT"},
            503: {"model": ErrorResponse, "description": "Модель или база недоступна"},
        },
    )
