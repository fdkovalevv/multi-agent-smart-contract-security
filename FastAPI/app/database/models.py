from datetime import datetime
from uuid import UUID, uuid4

from sqlalchemy import JSON, DateTime, String, func
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


class Base(DeclarativeBase):
    pass


class Prediction(Base):
    __tablename__ = "predictions"

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), index=True
    )
    # Для поиска повторных обращений достаточно отпечатка исходного текста.
    source_hash: Mapped[str] = mapped_column(String(64))
    model_name: Mapped[str] = mapped_column(String(100))
    model_version: Mapped[str] = mapped_column(String(64))
    threshold: Mapped[float]
    duration_ms: Mapped[float]
    results: Mapped[list[dict[str, str | float | bool]]] = mapped_column(JSON)
    # Фильтрация истории не требует разбора JSON каждой записи.
    has_detections: Mapped[bool]
