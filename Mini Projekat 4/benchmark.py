"""Faza 5: poređenje svih verzija na istim podacima.

Za svaku veličinu skupa svaka verzija se pokreće REPEATS puta i uzima se medijana.
Ubrzanje je medijana bazne verzije podijeljena medijanom te verzije.

Numba funkciju prevodi pri prvom pozivu. Taj poziv mjerimo posebno, prije svih
ostalih, pa u medijani nema kompilacije. Kod multiprocessing-a je pokretanje
procesa uračunato u svako mjerenje.
"""

import statistics
import time
from pathlib import Path

import pandas as pd
from pandas.testing import assert_frame_equal

import baseline
import optimized_mp
import optimized_numba
import optimized_numpy
from data_gen import generate_sales, validate_sales

STORE_COUNTS = [2, 20, 80]  # 20 prodavnica je osnovni skup
REPEATS = 5
VERSIONS = {
    "Čisti Python (bazna)": baseline.compute_demand_features,
    "Multiprocessing": optimized_mp.compute_demand_features,
    "NumPy": optimized_numpy.compute_demand_features,
    "Numba": optimized_numba.compute_demand_features,
}
RESULTS_DIR = Path(__file__).parent / "results"


def timed(function, df: pd.DataFrame) -> tuple[float, pd.DataFrame]:
    start = time.perf_counter()
    result = function(df)
    return time.perf_counter() - start, result


def is_same(result: pd.DataFrame, expected: pd.DataFrame) -> bool:
    """Isto poređenje kao u testovima: float uz toleranciju 1e-9."""
    try:
        assert_frame_equal(result, expected, check_exact=False, rtol=1e-9, atol=1e-9)
    except AssertionError:
        return False
    return True


def benchmark_size(n_stores: int) -> list[dict]:
    """Izmjeri sve verzije na skupu sa n_stores prodavnica."""
    df = generate_sales(n_stores=n_stores)
    validate_sales(df)
    print(f"\n{len(df):,} redova", flush=True)

    rows = []
    for version, function in VERSIONS.items():
        times = []
        for _ in range(REPEATS):
            elapsed, result = timed(function, df)
            times.append(elapsed)
        median = statistics.median(times)
        if function is baseline.compute_demand_features:
            expected, baseline_median = result, median
        rows.append(
            {
                "verzija": version,
                "redova": len(df),
                "medijana_s": median,
                "min_s": min(times),
                "max_s": max(times),
                "ubrzanje": baseline_median / median,
                "isti_rezultat": "da" if is_same(result, expected) else "ne",
            }
        )
        print(f"  {version}: " + ", ".join(f"{t:.4f}" for t in times) + " s", flush=True)
    return rows


def main() -> None:
    first_call, _ = timed(optimized_numba.compute_demand_features, generate_sales())
    print(f"Numba, prvi poziv na osnovnom skupu (sa kompilacijom): {first_call:.4f} s")

    rows = []
    for n_stores in STORE_COUNTS:
        rows += benchmark_size(n_stores)
    table = pd.DataFrame(rows)

    formats = {column: "{:.4f}".format for column in ["medijana_s", "min_s", "max_s"]}
    formats |= {"redova": "{:,}".format, "ubrzanje": "{:.2f}".format}
    print(f"\nMedijana {REPEATS} ponavljanja:")
    print(table.to_string(index=False, formatters=formats))

    RESULTS_DIR.mkdir(exist_ok=True)
    table.to_csv(RESULTS_DIR / "benchmark.csv", index=False)
    print("\nSačuvano: results/benchmark.csv")


if __name__ == "__main__":
    main()
