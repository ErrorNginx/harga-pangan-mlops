"""Model LightGBM: menebak perubahan harga 7 hari ke depan."""

from typing import Any

import lightgbm as lgb
import numpy as np
import pandas as pd

from harga_pangan.config import CITIES, COMMODITIES

CATEGORIES = {
    "city": [city.name for city in CITIES],
    "commodity": list(COMMODITIES.values()),
}
NUMERIC_FEATURES = [
    "change_previous",
    "change_7d",
    "change_14d",
    "change_28d",
    "change_from_avg_7d",
    "change_from_avg_28d",
    "change_from_min_28d",
    "change_from_max_28d",
    "change_7d_all_cities",
    "day_of_week",
    "target_month",
    "target_days_to_lebaran",
    "target_is_ramadan",
    "workdays_until_target",
]

PARAMS = {
    "num_trees": 200,
    "objective": "l1",
    "num_leaves": 7,
    "min_data_in_leaf": 200,
    "learning_rate": 0.03,
    "feature_fraction": 0.8,
    "bagging_fraction": 0.8,
    "bagging_freq": 1,
    "seed": 42,
    "deterministic": True,
    "num_threads": 4,
    "verbose": -1,
}

# Dilatih berdampingan. Pemenangnya dipilih di periode validasi, bukan di periode tes.
CANDIDATES = {
    "boosting-kecil": PARAMS,
    "boosting-besar": PARAMS | {"num_leaves": 31, "min_data_in_leaf": 50},
    "random-forest": PARAMS | {"boosting": "rf", "num_leaves": 63, "min_data_in_leaf": 50},
}


def make_inputs(df: pd.DataFrame) -> pd.DataFrame:
    """Kolom masukan model. Daftar kategori tetap, supaya kodenya sama saat latihan dan prediksi."""
    inputs = df[NUMERIC_FEATURES].astype(float)
    for column, values in CATEGORIES.items():
        inputs[column] = pd.Categorical(df[column], categories=values)
    return inputs


def train_model(df: pd.DataFrame, params: dict[str, Any] = PARAMS) -> lgb.Booster:
    # Target berupa perubahan relatif, supaya kota mahal dan murah bisa memakai satu model.
    # Menebak 0 berarti sama dengan pembanding "harga tetap".
    target = np.log(df["target_price"].astype(float) / df["price"])
    settings = {key: value for key, value in params.items() if key != "num_trees"}
    dataset = lgb.Dataset(make_inputs(df), target)
    return lgb.train(settings, dataset, num_boost_round=params["num_trees"])


def predict_price(model: lgb.Booster, df: pd.DataFrame) -> pd.Series:
    change = model.predict(make_inputs(df))
    return df["price"] * np.exp(change)
