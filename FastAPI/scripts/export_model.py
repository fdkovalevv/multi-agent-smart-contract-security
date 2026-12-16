"""Воспроизводим выбранный в чекпойнте 3 вариант, без повторного подбора на test."""

import argparse
from hashlib import sha256
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
import sklearn
from sklearn.calibration import CalibratedClassifierCV
from sklearn.ensemble import GradientBoostingClassifier
from sklearn.metrics import f1_score
from sklearn.model_selection import StratifiedGroupKFold

from app.schemas.prediction import ModelInfo
from app.services.features import SWCS, transform

DATA_SHA256 = "73047edbd26e6bab7cfebefa05b650f597e249eb349b8c07792dc71c72dbc459"
THRESHOLD = 0.2
SEED = 42


def train_models(train: pd.DataFrame) -> dict[int, CalibratedClassifierCV]:
    models = {}
    for swc in SWCS:
        # Неизвестная метка и отрицательная метка имеют разный смысл.
        column = f"swc_{swc}"
        known = train.dropna(subset=[column])
        x = transform(known)
        y = known[column].astype(int)
        # Родственные контракты остаются в одном фолде при калибровке.
        splitter = StratifiedGroupKFold(n_splits=5, shuffle=True, random_state=SEED)
        folds = list(splitter.split(x, y, known["group_id"]))
        model = CalibratedClassifierCV(
            GradientBoostingClassifier(random_state=SEED),
            method="sigmoid",
            cv=folds,
            ensemble=False,
        )
        models[swc] = model.fit(x, y)
    return models


def macro_f1(models: dict[int, CalibratedClassifierCV], part: pd.DataFrame) -> float:
    scores = []
    x = transform(part)
    for swc, model in models.items():
        labels = part[f"swc_{swc}"]
        known = labels.notna()
        predicted = model.predict_proba(x.loc[known])[:, 1] >= THRESHOLD
        scores.append(f1_score(labels.loc[known].astype(int), predicted))
    return round(float(np.mean(scores)), 4)


def export_model(dataset: Path, directory: Path) -> None:
    if sha256(dataset.read_bytes()).hexdigest() != DATA_SHA256:
        raise ValueError("Содержимое contracts.csv отличается от данных чекпойнта 3.")
    data = pd.read_csv(dataset, index_col="entity_id").sort_index()
    data = data.loc[data["model_eligible_preliminary"]]
    models = train_models(data.loc[data.partition == "train"])
    directory.mkdir(exist_ok=True, parents=True)
    artifact = directory / "model.joblib"
    joblib.dump(models, artifact, compress=3)
    info = ModelInfo(
        model_name="Calibrated Gradient Boosting",
        model_version="1.0.0",
        threshold=THRESHOLD,
        validation_macro_f1=macro_f1(models, data.loc[data.partition == "validation"]),
        test_macro_f1=macro_f1(models, data.loc[data.partition == "test"]),
        sklearn_version=sklearn.__version__,
        dataset_sha256=DATA_SHA256,
        model_sha256=sha256(artifact.read_bytes()).hexdigest(),
    )
    (directory / "metadata.json").write_text(info.model_dump_json(indent=2) + "\n")
    print(info.model_dump_json(indent=2))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dataset", type=Path, default=Path("../data/processed/contracts.csv"))
    parser.add_argument("--output", type=Path, default=Path("reproduced"))
    args = parser.parse_args()
    export_model(args.dataset, args.output)
