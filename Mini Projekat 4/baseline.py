"""Spora bazna verzija: obilježja za prognozu potražnje u čistom Pythonu.

Za svaki red (prodavnica, proizvod, dan) računamo:
  ma_7        prosjek prodaje za prethodnih 7 dana
  ma_30       prosjek prodaje za prethodnih 30 dana
  zscore      (prodaja danas - ma_30) / standardna devijacija prethodnih 30 dana
  is_anomaly  True ako je |zscore| > 3

Današnji dan ne ulazi u prozor. Model za prognozu ne smije da vidi vrijednost
koju predviđa, a skok prodaje ne smije da poveća prosjek sa kojim ga poredimo.

Pandas ovdje služi samo za ulaz i izlaz. Sav račun je u Python petljama.
"""

import math
import time

import pandas as pd

from data_gen import generate_sales, validate_sales

SHORT_WINDOW = 7
LONG_WINDOW = 30
Z_THRESHOLD = 3.0


def trailing_mean(values: list[int], end: int, window: int) -> float:
    """Prosjek za `window` dana prije pozicije `end` (bez samog `end`)."""
    if end < window:
        return math.nan  # nema dovoljno istorije
    total = 0
    for i in range(end - window, end):
        total += values[i]
    return total / window


def trailing_std(values: list[int], end: int, window: int, mean: float) -> float:
    """Uzoračka standardna devijacija (ddof=1) za isti prozor."""
    if end < window:
        return math.nan
    squared = 0.0
    for i in range(end - window, end):
        deviation = values[i] - mean
        squared += deviation * deviation
    return math.sqrt(squared / (window - 1))


def z_score(value: int, mean: float, std: float) -> float:
    """Z-score, ili NaN ako nema istorije ili su sve vrijednosti u prozoru iste."""
    if math.isnan(std) or std == 0.0:
        return math.nan
    return (value - mean) / std


def compute_demand_features(df: pd.DataFrame) -> pd.DataFrame:
    """Vrati kopiju ulaza sa kolonama ma_7, ma_30, zscore i is_anomaly.

    Ulaz mora da prođe `validate_sales` (sortiran, bez preskočenih dana).
    """
    # Grupisanje: za svaki par (prodavnica, proizvod) jedna vremenska serija.
    series: dict[tuple[int, int], list[int]] = {}
    for store, product, units in zip(
        df["store_id"].tolist(), df["product_id"].tolist(), df["units_sold"].tolist()
    ):
        series.setdefault((store, product), []).append(units)

    ma_7: list[float] = []
    ma_30: list[float] = []
    zscore: list[float] = []
    is_anomaly: list[bool] = []

    # Ulaz je sortiran, pa redoslijed serija u rječniku prati redoslijed redova.
    for values in series.values():
        for day, units in enumerate(values):
            short_mean = trailing_mean(values, day, SHORT_WINDOW)
            long_mean = trailing_mean(values, day, LONG_WINDOW)
            long_std = trailing_std(values, day, LONG_WINDOW, long_mean)
            z = z_score(units, long_mean, long_std)

            ma_7.append(short_mean)
            ma_30.append(long_mean)
            zscore.append(z)
            is_anomaly.append(abs(z) > Z_THRESHOLD)  # za NaN daje False

    return df.assign(ma_7=ma_7, ma_30=ma_30, zscore=zscore, is_anomaly=is_anomaly)


def main() -> None:
    df = generate_sales()
    validate_sales(df)

    start = time.perf_counter()
    result = compute_demand_features(df)
    elapsed = time.perf_counter() - start

    print(f"Broj redova:       {len(result):,}")
    print(f"Vrijeme (1 mjer.): {elapsed:.2f} s  (orijentaciono, pravo mjerenje je u fazi 2)")
    print(f"Redova sa NaN z:   {result['zscore'].isna().sum():,}")
    print(f"Broj anomalija:    {result['is_anomaly'].sum():,}")
    print("\nDani 29-33 prve serije (prvi ma_30 se pojavljuje 31. dana):")
    print(result.iloc[28:33].to_string(index=False, float_format="%.4f"))
    print("\nPrvih 5 anomalija:")
    anomalies = result[result["is_anomaly"]].head()
    print(anomalies.to_string(index=False, float_format="%.4f"))


if __name__ == "__main__":
    main()
