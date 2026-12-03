"""NumPy verzija: kumulativne sume umjesto petlje kroz prozor.

Ako je cumulative[i] zbir svih vrijednosti prije reda i, onda je zbir prethodnih
30 vrijednosti cumulative[i] - cumulative[i - 30]. To je jedno oduzimanje bez
obzira na dužinu prozora. Za devijaciju na isti način treba i zbir kvadrata.
"""

import time

import numpy as np
import pandas as pd

from baseline import LONG_WINDOW, SHORT_WINDOW, Z_THRESHOLD
from data_gen import generate_sales, validate_sales


def day_in_series(store: np.ndarray, product: np.ndarray) -> np.ndarray:
    """Redni broj dana unutar serije (od 0), za svaki red."""
    is_start = np.ones(len(store), dtype=bool)
    is_start[1:] = (store[1:] != store[:-1]) | (product[1:] != product[:-1])
    starts = np.flatnonzero(is_start)
    lengths = np.diff(starts, append=len(store))
    return np.arange(len(store)) - np.repeat(starts, lengths)


def cumulative_sum(values: np.ndarray) -> np.ndarray:
    """Kumulativna suma sa nulom na početku: rezultat[i] je zbir prije reda i."""
    return np.concatenate(([0], np.cumsum(values)))


def compute_demand_features(df: pd.DataFrame) -> pd.DataFrame:
    """Isti ulaz i izlaz kao baseline.compute_demand_features."""
    units = df["units_sold"].to_numpy(dtype=np.int64)
    day = day_in_series(df["store_id"].to_numpy(), df["product_id"].to_numpy())

    ma_7 = np.full(len(df), np.nan)
    ma_30 = np.full(len(df), np.nan)
    zscore = np.full(len(df), np.nan)

    # Sume idu kroz sve serije odjednom. Prozor ipak ne prelazi granicu serije,
    # jer računamo samo redove koji u svojoj seriji imaju dovoljno istorije.
    cum_units = cumulative_sum(units)
    rows = np.flatnonzero(day >= SHORT_WINDOW)
    ma_7[rows] = (cum_units[rows] - cum_units[rows - SHORT_WINDOW]) / SHORT_WINDOW

    cum_squares = cumulative_sum(units * units)
    rows = np.flatnonzero(day >= LONG_WINDOW)
    total = cum_units[rows] - cum_units[rows - LONG_WINDOW]
    squares = cum_squares[rows] - cum_squares[rows - LONG_WINDOW]
    ma_30[rows] = total / LONG_WINDOW

    # Varijansa je spread / (n * (n - 1)). Brojilac je cijeli broj, pa je tačno 0
    # kad su sve vrijednosti u prozoru iste. Tada z-score ostaje NaN.
    spread = LONG_WINDOW * squares - total * total
    varies = spread > 0
    rows = rows[varies]
    std = np.sqrt(spread[varies] / (LONG_WINDOW * (LONG_WINDOW - 1)))
    zscore[rows] = (units[rows] - ma_30[rows]) / std

    return df.assign(
        ma_7=ma_7, ma_30=ma_30, zscore=zscore, is_anomaly=np.abs(zscore) > Z_THRESHOLD
    )


def main() -> None:
    df = generate_sales()
    validate_sales(df)

    start = time.perf_counter()
    result = compute_demand_features(df)
    elapsed = time.perf_counter() - start

    print(f"NumPy, {len(result):,} redova")
    print(f"Vrijeme (1 mjer.): {elapsed:.4f} s  (orijentaciono)")
    print(f"Broj anomalija:    {result['is_anomaly'].sum():,}")


if __name__ == "__main__":
    main()
