from hashlib import sha256
from pathlib import Path
from time import perf_counter

import joblib
import sklearn
from sklearn.calibration import CalibratedClassifierCV

from app.database.models import Prediction
from app.schemas.prediction import ClassResult, ModelInfo
from app.services.features import SWCS, example_features

MODEL_DIR = Path(__file__).resolve().parents[2] / "models"


class Classifier:
    def __init__(self, directory: Path = MODEL_DIR) -> None:
        self.info = ModelInfo.model_validate_json((directory / "metadata.json").read_text())
        if self.info.sklearn_version != sklearn.__version__:
            raise ValueError("Для загрузки модели нужна та же версия scikit-learn.")
        # Сверяем локальный артефакт с метаданными релиза до загрузки.
        artifact = directory / "model.joblib"
        if sha256(artifact.read_bytes()).hexdigest() != self.info.model_sha256:
            raise ValueError("Контрольная сумма модели не совпадает с метаданными.")
        self.models: dict[int, CalibratedClassifierCV] = joblib.load(artifact)
        if set(self.models) != set(SWCS):
            raise ValueError("Неполный набор моделей SWC.")

    def predict(self, source: str) -> Prediction:
        start = perf_counter()
        features = example_features(source)
        results = []
        for swc in SWCS:
            # Каждая модель оценивает свой класс независимо от остальных семи.
            probability = float(self.models[swc].predict_proba(features)[0, 1])
            results.append(
                ClassResult(
                    swc=f"SWC-{swc}",
                    probability=probability,
                    detected=probability >= self.info.threshold,
                )
            )
        return Prediction(
            source_hash=sha256(source.encode()).hexdigest(),
            model_name=self.info.model_name,
            model_version=self.info.model_version,
            threshold=self.info.threshold,
            results=[item.model_dump() for item in results],
            has_detections=any(item.detected for item in results),
            duration_ms=round((perf_counter() - start) * 1000, 3),
        )
