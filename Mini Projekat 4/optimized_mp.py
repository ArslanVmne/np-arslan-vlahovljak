"""Multiprocessing verzija: bazna funkcija, po jedna prodavnica u svakom zadatku.

Račun je namjerno isti kao u baseline.py. Tako se vidi koliko donosi samo
paralelizacija, bez boljeg algoritma.

Na Windowsu svaki novi proces pokreće svoj Python i ponovo uvozi pandas, a
podaci se procesima šalju kao kopija. To vrijeme je uračunato u svaki poziv.
"""

import os
import time
from concurrent.futures import ProcessPoolExecutor

import pandas as pd

import baseline
from data_gen import generate_sales, validate_sales

# os.cpu_count() broji niti. Na procesoru sa dvije niti po jezgru ovo je broj jezgara.
N_WORKERS = max(1, (os.cpu_count() or 1) // 2)


def compute_demand_features(df: pd.DataFrame, n_workers: int = N_WORKERS) -> pd.DataFrame:
    """Isti ulaz i izlaz kao baseline.compute_demand_features."""
    stores = [store_df for _, store_df in df.groupby("store_id", sort=False)]
    with ProcessPoolExecutor(max_workers=n_workers) as pool:
        # map vraća rezultate redoslijedom kojim su prodavnice poslate.
        results = list(pool.map(baseline.compute_demand_features, stores))
    return pd.concat(results)


def main() -> None:
    df = generate_sales()
    validate_sales(df)

    start = time.perf_counter()
    result = compute_demand_features(df)
    elapsed = time.perf_counter() - start

    print(f"Multiprocessing, {len(result):,} redova, {N_WORKERS} procesa")
    print(f"Vrijeme (1 mjer.): {elapsed:.4f} s  (orijentaciono, sa pokretanjem procesa)")
    print(f"Broj anomalija:    {result['is_anomaly'].sum():,}")


# Bez ove provjere bi na Windowsu svaki novi proces ponovo pokrenuo main().
if __name__ == "__main__":
    main()
