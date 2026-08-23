#!/usr/bin/env python3
"""Create the transparent messy demonstration from scikit-learn's UCI Wine copy."""

from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.datasets import load_wine


ROOT = Path(__file__).resolve().parents[1]
SEED = 20260824


def main() -> None:
    rng = np.random.default_rng(SEED)
    dataset = load_wine(as_frame=True)
    original = dataset.data.copy()
    original.insert(0, "sample_id", [f"WINE-{index:04d}" for index in range(1, len(original) + 1)])
    cultivar_map = {0: "Cultivar A", 1: "Cultivar B", 2: "Cultivar C"}
    original.insert(1, "cultivar", dataset.target.map(cultivar_map))
    original.to_csv(ROOT / "data" / "source" / "wine_recognition_original.csv", index=False)

    messy = original.rename(columns={
        "sample_id": " Sample ID ",
        "cultivar": "Cultivar ",
        "alcohol": "Alcohol (%)",
        "malic_acid": "Malic Acid",
        "alcalinity_of_ash": "Alcalinity of Ash",
        "magnesium": "Magnesium mg/L",
        "total_phenols": "Total Phenols",
        "nonflavanoid_phenols": "Nonflavanoid Phenols",
        "color_intensity": "Color Intensity",
        "od280/od315_of_diluted_wines": "OD280 OD315 of Diluted Wines",
        "proline": "Proline Value",
    }).astype(object).copy()

    # Mixed numeric formatting and explicit missing tokens.
    messy["Alcohol (%)"] = messy["Alcohol (%)"].map(lambda value: f"{value:.2f}")
    for index in rng.choice(messy.index, 24, replace=False):
        messy.loc[index, "Alcohol (%)"] = f"  {messy.loc[index, 'Alcohol (%)']}  "
    for index, value in zip(rng.choice(messy.index, 3, replace=False), ["-4.20", "-7.10", "31.50"]):
        messy.loc[index, "Alcohol (%)"] = value

    messy["Proline Value"] = messy["Proline Value"].map(lambda value: f"{int(value):,}")
    for column, count, tokens in [
        ("Magnesium mg/L", 6, ["N/A", "?", "", "missing", "--", "NA"]),
        ("hue", 7, ["N/A", "?", "", "missing", "null", "--", "NA"]),
        ("Proline Value", 4, ["N/A", "?", "", "missing"]),
    ]:
        indexes = rng.choice(messy.index, count, replace=False)
        for index, token in zip(indexes, tokens):
            messy.loc[index, column] = token

    for index in rng.choice(messy.index, 2, replace=False):
        messy.loc[index, "Magnesium mg/L"] = 999

    # Category casing, separator, and whitespace variants.
    cultivar_indexes = rng.choice(messy.index, 24, replace=False)
    variants = {
        "Cultivar A": ["cultivar a", "CULTIVAR-A", " Cultivar A "],
        "Cultivar B": ["cultivar b", "CULTIVAR-B", " Cultivar B "],
        "Cultivar C": ["cultivar c", "CULTIVAR-C", " Cultivar C "],
    }
    for index in cultivar_indexes:
        canonical = messy.loc[index, "Cultivar "]
        messy.loc[index, "Cultivar "] = rng.choice(variants[canonical])

    # Exact ingestion replays are appended after other issues are introduced.
    replay = messy.loc[rng.choice(messy.index, 12, replace=False)].copy()
    messy = pd.concat([messy, replay], ignore_index=True)
    messy = messy.sample(frac=1, random_state=SEED).reset_index(drop=True)
    messy.to_csv(ROOT / "data" / "demo" / "wine_recognition_messy.csv", index=False)

    print(f"Original real records: {len(original)}")
    print(f"Messy demonstration rows: {len(messy)}")


if __name__ == "__main__":
    main()
