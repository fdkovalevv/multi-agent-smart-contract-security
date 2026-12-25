from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field


class PredictionRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    source_code: str = Field(max_length=4096, description="Текст одного учебного примера")


class ClassResult(BaseModel):
    swc: str
    probability: float = Field(ge=0, le=1)
    detected: bool = Field(description="Оценка достигла порога модели")


class PredictionResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    created_at: datetime
    model_name: str
    model_version: str
    threshold: float
    results: list[ClassResult] = Field(min_length=8, max_length=8)
    duration_ms: float = Field(ge=0, description="Подготовка признаков и прогноз в мс")


class ModelInfo(BaseModel):
    model_name: str
    model_version: str
    threshold: float = Field(ge=0, le=1)
    validation_macro_f1: float = Field(ge=0, le=1)
    test_macro_f1: float = Field(ge=0, le=1)
    sklearn_version: str
    dataset_sha256: str
    model_sha256: str


class InfoResponse(BaseModel):
    description: str
    model: ModelInfo
    classes: list[str]
    examples: list[PredictionRequest]


class HealthResponse(BaseModel):
    model_ready: bool
    database_ready: bool
