"""Numba verzija: jedna petlja kroz redove, prevedena u mašinski kod.

Prozor klizi: kad pređemo na sljedeći dan, zbiru dodamo novu vrijednost i
oduzmemo onu koja je ispala iz prozora. Zato nema unutrašnje petlje.

Numba prevodi funkciju pri prvom pozivu u svakom procesu. Prevod ne čuvamo na
disku (cache=True), da bi se to vrijeme uvijek moglo izmjeriti odvojeno.
"""

import time

import numpy as np
import pandas as pd
from numba import njit

from baseline import LONG_WINDOW, SHORT_WINDOW, Z_THRESHOLD
from data_gen import generate_sales, validate_sales


@njit
def rolling_features(
    store: np.ndarray, product: np.ndarray, units: np.ndarray
) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Vrati nizove ma_7, ma_30 i zscore."""
    n = len(units)
    ma_7 = np.full(n, np.nan)
    ma_30 = np.full(n, np.nan)
    zscore = np.full(n, np.nan)

    day = 0  # redni broj dana unutar serije
    short_total = long_total = long_squares = 0
    for i in range(n):
        if i > 0 and (store[i] != store[i - 1] or product[i] != product[i - 1]):
            # Počinje nova serija, pa prozor kreće ispočetka.
            day = 0
            short_total = long_total = long_squares = 0

        # Ovdje su u zbirovima samo prethodni dani, bez današnjeg.
        if day >= SHORT_WINDOW:
            ma_7[i] = short_total / SHORT_WINDOW
        if day >= LONG_WINDOW:
            ma_30[i] = long_total / LONG_WINDOW
            # Cijeli broj, tačno 0 kad su sve vrijednosti u prozoru iste.
            spread = LONG_WINDOW * long_squares - long_total * long_total
            if spread > 0:
                std = np.sqrt(spread / (LONG_WINDOW * (LONG_WINDOW - 1)))
                zscore[i] = (units[i] - ma_30[i]) / std

        # Današnji dan ulazi u prozor za sutra, a najstariji ispada.
        short_total += units[i]
        long_total += units[i]
        long_squares += units[i] * units[i]
        if day >= SHORT_WINDOW:
            short_total -= units[i - SHORT_WINDOW]
        if day >= LONG_WINDOW:
            oldest = units[i - LONG_WINDOW]
            long_total -= oldest
            long_squares -= oldest * oldest
        day += 1

    return ma_7, ma_30, zscore


def compute_demand_features(df: pd.DataFrame) -> pd.DataFrame:
    """Isti ulaz i izlaz kao baseline.compute_demand_features."""
    ma_7, ma_30, zscore = rolling_features(
        df["store_id"].to_numpy(),
        df["product_id"].to_numpy(),
        df["units_sold"].to_numpy(dtype=np.int64),
    )
    return df.assign(
        ma_7=ma_7, ma_30=ma_30, zscore=zscore, is_anomaly=np.abs(zscore) > Z_THRESHOLD
    )


def main() -> None:
    df = generate_sales()
    validate_sales(df)

    times = []
    for _ in range(2):
        start = time.perf_counter()
        result = compute_demand_features(df)
        times.append(time.perf_counter() - start)

    print(f"Numba, {len(result):,} redova")
    print(f"Prvi poziv:        {times[0]:.4f} s  (sa kompilacijom)")
    print(f"Drugi poziv:       {times[1]:.4f} s  (orijentaciono)")
    print(f"Broj anomalija:    {result['is_anomaly'].sum():,}")


if __name__ == "__main__":
    main()
