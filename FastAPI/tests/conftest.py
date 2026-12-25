from collections.abc import Iterator

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import Connection, create_engine
from sqlalchemy.orm import Session
from sqlalchemy.pool import NullPool

from app.config import get_settings
from app.database.session import get_session
from app.main import app


@pytest.fixture
def db_connection() -> Iterator[Connection]:
    # Соединение теста живёт дольше TestClient, который закрывает пул приложения.
    engine = create_engine(get_settings().database_url, poolclass=NullPool)
    with engine.connect() as connection:
        # Даже при ошибке поиска таблицы запрос не перейдёт в схему public.
        connection.exec_driver_sql("SET LOCAL search_path TO pg_temp")
        connection.exec_driver_sql(
            "CREATE TEMP TABLE predictions (LIKE public.predictions INCLUDING ALL) ON COMMIT DROP"
        )
        yield connection
        # При закрытии соединения SQLAlchemy откатывает всю транзакцию теста.


@pytest.fixture
def client(db_connection: Connection, monkeypatch: pytest.MonkeyPatch) -> Iterator[TestClient]:
    def test_session() -> Iterator[Session]:
        # Каждый запрос получает свою сессию внутри общей транзакции теста.
        with Session(
            db_connection, expire_on_commit=False, join_transaction_mode="create_savepoint"
        ) as session:
            yield session

    monkeypatch.setattr(app, "dependency_overrides", {get_session: test_session})
    with TestClient(app) as test_client:
        yield test_client


@pytest.fixture
def auth_headers(client: TestClient) -> dict[str, str]:
    settings = get_settings()
    response = client.post(
        "/auth/token",
        data={
            "username": settings.demo_username,
            "password": settings.demo_password.get_secret_value(),
        },
    )
    assert response.status_code == 200
    return {"Authorization": f"Bearer {response.json()['access_token']}"}
