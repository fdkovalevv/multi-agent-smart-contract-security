import re

import numpy as np
import pandas as pd

SWCS = (101, 104, 107, 113, 114, 115, 120, 128)
FEATURE_COLUMNS = [
    "n_tokens",
    "n_code_lines",
    "n_functions",
    "n_modifiers",
    "n_loops",
    "n_require",
    "n_assert",
    "n_low_level_calls",
    "n_delegatecall",
    "n_send_transfer",
    "n_tx_origin",
    "n_timestamp",
    "n_selfdestruct",
    "n_assembly",
]

EXAMPLES = {
    "Counter": "contract Counter { uint256 public value; }",
    "Sum": """contract Sum {
    function sumToTen() public pure returns (uint256 total) {
        for (uint256 i = 1; i <= 10; i++) {
            total += i;
        }
    }
}""",
    "Score": """contract Score {
    uint256 public points;

    function add(uint256 amount) public {
        require(amount > 0);
        points += amount;
    }

    function reset() public {
        points = 0;
    }
}""",
}


def transform(counts: pd.DataFrame) -> pd.DataFrame:
    # Порядок столбцов и преобразование такие же, как у «Счётчиков» в чекпойнте 3.
    return np.log1p(counts[FEATURE_COLUMNS])


def tokens(source: str) -> list[str]:
    # Для учебных шаблонов достаточно чисел, имён, операторов и одиночных символов.
    return re.findall(r"[A-Za-z_]\w*|[0-9]+|\+=|\+\+|<=|\S", source)


class UnsupportedExample(ValueError):
    """Ввод не соответствует ни одному из учебных шаблонов."""


def example_features(source: str) -> pd.DataFrame:
    words = tokens(source)
    # Сравниваем токены, чтобы разрешить отступы и переносы строк в Swagger.
    if not any(words == tokens(example) for example in EXAMPLES.values()):
        raise UnsupportedExample("Выберите один из учебных контрактов из /info или Swagger.")

    # Остальные конструкции из EDA в этих примерах не встречаются.
    counts = dict.fromkeys(FEATURE_COLUMNS, 0)
    counts["n_tokens"] = len(words)
    counts["n_code_lines"] = sum(bool(line.strip()) for line in source.splitlines())
    counts["n_functions"] = words.count("function")
    counts["n_loops"] = words.count("for")
    counts["n_require"] = words.count("require")
    return transform(pd.DataFrame([counts]))
