import json
from datetime import UTC, datetime, timedelta
from hashlib import sha256
from pathlib import Path
from uuid import UUID, uuid4

import jwt
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import Connection, select

from app.config import get_settings
from app.database.models import Prediction
from app.main import app
from app.services.features import EXAMPLES, SWCS

# Эталон получен из predict_scores выбранного варианта в ноутбуке чекпойнта 3.
SCORES = json.loads(Path(__file__).with_name("notebook_scores.json").read_text())


def test_info_and_docs(client: TestClient) -> None:
    response = client.get("/info")
    assert response.status_code == 200
    info = response.json()
    assert info["model"]["threshold"] == 0.2
    assert info["model"]["validation_macro_f1"] == 0.5984
    assert info["model"]["test_macro_f1"] == 0.6269
    assert info["classes"] == [f"SWC-{swc}" for swc in SWCS]
    assert len(info["examples"]) == 3
    assert client.get("/docs").status_code == 200
    paths = client.get("/openapi.json").json()["paths"]
    forward = paths["/forward"]["post"]
    assert forward["security"]
    examples = forward["requestBody"]["content"]["application/json"]["examples"]
    assert [example["value"] for example in examples.values()] == info["examples"]


def test_health(client: TestClient, monkeypatch: pytest.MonkeyPatch) -> None:
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"model_ready": True, "database_ready": True}
    monkeypatch.setattr(app.state, "classifier", None)
    assert client.get("/health").status_code == 503


def test_missing_table(client: TestClient, db_connection: Connection) -> None:
    db_connection.exec_driver_sql("DROP TABLE pg_temp.predictions")
    response = client.get("/health")
    assert response.status_code == 503
    assert response.json() == {"model_ready": True, "database_ready": False}


def test_wrong_password(client: TestClient) -> None:
    response = client.post(
        "/auth/token",
        data={"username": get_settings().demo_username, "password": uuid4().hex},
    )
    assert response.status_code == 401
    assert response.headers["www-authenticate"] == "Bearer"


def test_expired_token(client: TestClient) -> None:
    settings = get_settings()
    token = jwt.encode(
        {"sub": settings.demo_username, "exp": datetime.now(UTC) - timedelta(minutes=1)},
        settings.jwt_secret.get_secret_value(),
        algorithm="HS256",
    )
    response = client.get("/stats", headers={"Authorization": f"Bearer {token}"})
    assert response.status_code == 401


@pytest.mark.parametrize(
    ("method", "path"),
    [
        ("POST", "/forward"),
        ("GET", "/history"),
        ("GET", f"/history/{uuid4()}"),
        ("GET", "/stats"),
        ("DELETE", "/history"),
    ],
)
def test_protected_routes(client: TestClient, method: str, path: str) -> None:
    assert client.request(method, path).status_code == 401
    headers = {"Authorization": "Bearer invalid"}
    assert client.request(method, path, headers=headers).status_code == 401


@pytest.mark.parametrize(
    ("body", "status"),
    [
        ({}, 422),
        ({"source_code": 5}, 422),
        ({"source_code": "x" * 4097}, 422),
        ({"source_code": EXAMPLES["Counter"], "other": True}, 422),
        ({"source_code": "   "}, 400),
        ({"source_code": "contract {"}, 400),
        ({"source_code": "contract Other {}"}, 400),
    ],
)
def test_invalid_input(
    client: TestClient, auth_headers: dict[str, str], body: dict[str, object], status: int
) -> None:
    assert client.post("/forward", json=body, headers=auth_headers).status_code == status
    assert client.get("/stats", headers=auth_headers).json()["total_requests"] == 0


@pytest.mark.parametrize("name", EXAMPLES)
def test_matches_notebook(
    client: TestClient, auth_headers: dict[str, str], db_connection: Connection, name: str
) -> None:
    source = EXAMPLES[name]
    response = client.post("/forward", headers=auth_headers, json={"source_code": source})
    assert response.status_code == 200
    prediction = response.json()
    results = prediction["results"]
    assert prediction["threshold"] == 0.2
    assert prediction["duration_ms"] >= 0
    assert [r["swc"] for r in results] == [f"SWC-{swc}" for swc in SWCS]
    assert [r["probability"] for r in results] == pytest.approx(SCORES[name], abs=1e-7)
    assert [r["detected"] for r in results] == [p >= 0.2 for p in SCORES[name]]
    query = select(Prediction.source_hash).where(Prediction.id == UUID(prediction["id"]))
    assert db_connection.scalar(query) == sha256(source.encode()).hexdigest()
    stats = client.get("/stats", headers=auth_headers).json()
    assert stats["total_requests"] == 1
    assert stats["p99_ms"] == prediction["duration_ms"]


def test_model_checksum(tmp_path: Path) -> None:
    from app.services.prediction import MODEL_DIR, Classifier

    (tmp_path / "metadata.json").write_bytes((MODEL_DIR / "metadata.json").read_bytes())
    (tmp_path / "model.joblib").write_bytes(b"broken")
    with pytest.raises(ValueError, match="Контрольная сумма"):
        Classifier(tmp_path)
