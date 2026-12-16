from datetime import UTC, datetime
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import Connection, insert

from app.database.models import Prediction


@pytest.fixture
def history_ids(db_connection: Connection) -> list[str]:
    # Задаём даты и время обработки явно, чтобы тесты не зависели от скорости модели.
    ids = []
    for day, duration in enumerate([10, 20, 40, 90], start=1):
        prediction_id = uuid4()
        ids.append(str(prediction_id))
        detected = day % 2 == 0
        results = [
            {"swc": f"SWC-{swc}", "probability": 0.3 if detected else 0.1, "detected": detected}
            for swc in (101, 104, 107, 113, 114, 115, 120, 128)
        ]
        db_connection.execute(
            insert(Prediction).values(
                id=prediction_id,
                created_at=datetime(2026, 1, day, tzinfo=UTC),
                source_hash="a" * 64,
                model_name="test",
                model_version="1",
                threshold=0.2,
                duration_ms=duration,
                results=results,
                has_detections=detected,
            )
        )
    return ids


def test_saved_prediction(client: TestClient, auth_headers: dict[str, str]) -> None:
    response = client.post(
        "/forward",
        json={"source_code": "contract Counter { uint256 public value; }"},
        headers=auth_headers,
    )
    assert response.status_code == 200
    prediction = response.json()
    details = client.get(f"/history/{prediction['id']}", headers=auth_headers)
    assert details.status_code == 200
    assert details.json() == prediction
    assert client.get("/history", headers=auth_headers).json()["items"] == [prediction]


def test_missing_prediction(client: TestClient, auth_headers: dict[str, str]) -> None:
    assert client.get(f"/history/{uuid4()}", headers=auth_headers).status_code == 404


def test_pagination(
    client: TestClient, auth_headers: dict[str, str], history_ids: list[str]
) -> None:
    response = client.get("/history?limit=2&offset=1", headers=auth_headers)
    assert response.status_code == 200
    page = response.json()
    assert page["total"] == 4
    assert page["limit"] == 2
    assert page["offset"] == 1
    assert [item["id"] for item in page["items"]] == [history_ids[2], history_ids[1]]
    last = client.get("/history?offset=4", headers=auth_headers).json()
    assert last["items"] == []
    assert last["total"] == 4


@pytest.mark.parametrize(("detected", "index"), [("true", 3), ("false", 2)])
def test_filter_before_pagination(
    client: TestClient,
    auth_headers: dict[str, str],
    history_ids: list[str],
    detected: str,
    index: int,
) -> None:
    response = client.get(f"/history?detected={detected}&limit=1", headers=auth_headers)
    assert response.status_code == 200
    page = response.json()
    assert page["total"] == 2
    assert [item["id"] for item in page["items"]] == [history_ids[index]]


@pytest.mark.parametrize("query", ["limit=0", "offset=-1", "detected=invalid"])
def test_invalid_query(client: TestClient, auth_headers: dict[str, str], query: str) -> None:
    assert client.get(f"/history?{query}", headers=auth_headers).status_code == 422


@pytest.mark.usefixtures("history_ids")
def test_stats(client: TestClient, auth_headers: dict[str, str]) -> None:
    response = client.get("/stats", headers=auth_headers)
    assert response.status_code == 200
    # Между третьим и четвёртым значениями лежат оба верхних квантиля.
    assert response.json() == pytest.approx(
        {"total_requests": 4, "avg_time_ms": 40, "p50_ms": 30, "p95_ms": 82.5, "p99_ms": 88.5}
    )


def test_clear_history(
    client: TestClient, auth_headers: dict[str, str], history_ids: list[str]
) -> None:
    response = client.delete("/history", headers=auth_headers)
    assert response.status_code == 200
    assert response.json() == {"deleted_count": 4}
    assert client.get(f"/history/{history_ids[0]}", headers=auth_headers).status_code == 404
    assert client.delete("/history", headers=auth_headers).json() == {"deleted_count": 0}
    stats = client.get("/stats", headers=auth_headers)
    assert stats.status_code == 200
    assert stats.json() == {
        "total_requests": 0,
        "avg_time_ms": None,
        "p50_ms": None,
        "p95_ms": None,
        "p99_ms": None,
    }
