from uuid import UUID

from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session

from app.database.models import Prediction


def save_prediction(session: Session, prediction: Prediction) -> Prediction:
    # При ошибке записи SQLAlchemy автоматически откатит транзакцию.
    with session.begin():
        session.add(prediction)
    return prediction


def get_prediction(session: Session, prediction_id: UUID) -> Prediction | None:
    return session.get(Prediction, prediction_id)


def list_predictions(
    session: Session, limit: int, offset: int, detected: bool | None
) -> tuple[list[Prediction], int]:
    query = select(Prediction)
    if detected is not None:
        query = query.where(Prediction.has_detections.is_(detected))

    total = session.scalar(select(func.count()).select_from(query.subquery()))
    # Второй ключ фиксирует порядок при совпадении времени двух запросов.
    page = query.order_by(Prediction.created_at.desc(), Prediction.id.desc())
    predictions = session.scalars(page.limit(limit).offset(offset)).all()
    return list(predictions), total or 0


def clear_history(session: Session) -> int:
    with session.begin():
        result = session.connection().execute(delete(Prediction))
        return result.rowcount
