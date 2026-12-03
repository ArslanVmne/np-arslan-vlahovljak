"""Faza 4: Dask na skupu koji je 100 puta veći od osnovnog.

Svaka prodavnica je jedan Parquet fajl i jedna Dask particija. Posao je isti u
svim mjerenjima: pročitaj prodavnicu, izračunaj obilježja Numba verzijom i svedi
rezultat na jedan red. Poredimo:
  - jedan proces, obična petlja kroz prodavnice (bez Dask-a)
  - Dask LocalCluster sa 1, 2, 4 i 8 procesa

Pokretanje klastera i kompilacija Numbe mjere se odvojeno (kolona priprema_s).
"""

import argparse
import statistics
import tempfile
import time
from concurrent.futures import ProcessPoolExecutor
from functools import partial
from pathlib import Path

import dask.dataframe as dd
import pandas as pd
from dask.distributed import Client, LocalCluster
from pandas.testing import assert_frame_equal

from data_gen import generate_store, validate_sales
from optimized_numba import compute_demand_features

# Jedna prodavnica ima 730.000 redova, koliko i cijeli osnovni skup. Dask ima
# trošak po svakom zadatku, pa se mnogo malih particija ne isplati.
N_STORES = 100
N_PRODUCTS = 1000
N_DAYS = 730
WORKER_COUNTS = [1, 2, 4, 8]
REPEATS = 5
RESULTS_DIR = Path(__file__).parent / "results"


def write_store(store_id: int, folder: Path, n_products: int, n_days: int) -> Path:
    """Napravi podatke za jednu prodavnicu i sačuvaj ih kao Parquet fajl."""
    df = generate_store(store_id, n_products, n_days)
    validate_sales(df)
    path = folder / f"store_{store_id:04d}.parquet"
    df.to_parquet(path, index=False)
    return path


def read_store(path: Path) -> pd.DataFrame:
    # Bez use_threads=False bi čitanje i u "jednom procesu" koristilo više jezgara.
    return pd.read_parquet(path, use_threads=False)


def summarize(features: pd.DataFrame) -> pd.DataFrame:
    """Svedi jednu prodavnicu na jedan red. Zbirovi služe i za poređenje rezultata."""
    return pd.DataFrame(
        {
            "store_id": [features["store_id"].iloc[0]],
            "rows": [len(features)],
            "units_sold": [features["units_sold"].sum()],
            "ma_7_sum": [features["ma_7"].sum()],
            "ma_30_sum": [features["ma_30"].sum()],
            "zscore_sum": [features["zscore"].sum()],
            "anomalies": [features["is_anomaly"].sum()],
        }
    )


def run_single(paths: list[Path]) -> pd.DataFrame:
    """Jedan proces: prodavnice jedna za drugom."""
    parts = [summarize(compute_demand_features(read_store(path))) for path in paths]
    return pd.concat(parts, ignore_index=True)


def run_dask(paths: list[Path]) -> pd.DataFrame:
    """Isti posao, ali Dask dijeli particije procesima u klasteru."""
    sales = dd.from_map(read_store, paths)  # jedan fajl = jedna particija
    features = sales.map_partitions(compute_demand_features)
    # Svodimo rezultat u samom procesu, da ne šaljemo milione redova nazad.
    return features.map_partitions(summarize).compute().reset_index(drop=True)


def warm_up(path: Path) -> None:
    """Obradi jednu prodavnicu, da se Numba funkcija prevede u ovom procesu."""
    run_single([path])


def measure(run, paths: list[Path]) -> tuple[list[float], pd.DataFrame]:
    times = []
    for _ in range(REPEATS):
        start = time.perf_counter()
        result = run(paths)
        times.append(time.perf_counter() - start)
    return times, result


def compare(paths: list[Path]) -> pd.DataFrame:
    """Izmjeri jedan proces i Dask, i provjeri da su rezultati isti."""
    start = time.perf_counter()
    warm_up(paths[0])
    setup = time.perf_counter() - start
    times, expected = measure(run_single, paths)
    single_median = statistics.median(times)
    n_rows = expected["rows"].sum()
    print(f"Anomalija ukupno: {expected['anomalies'].sum():,}\n")

    table = []

    def add_row(version: str, workers: int, setup: float, times: list[float]) -> None:
        median = statistics.median(times)
        table.append(
            {
                "verzija": version,
                "procesa": workers,
                "redova": n_rows,
                "priprema_s": setup,
                "medijana_s": median,
                "min_s": min(times),
                "max_s": max(times),
                "ubrzanje": single_median / median,
            }
        )
        seconds = ", ".join(f"{t:.2f}" for t in times)
        print(f"{version}, broj procesa {workers}: {seconds} s", flush=True)

    add_row("jedan proces", 1, setup, times)

    for workers in WORKER_COUNTS:
        start = time.perf_counter()
        # Procesi umjesto niti: pandas i naša Numba funkcija drže GIL.
        with (
            LocalCluster(n_workers=workers, threads_per_worker=1, dashboard_address=None) as cluster,
            Client(cluster) as client,
        ):
            client.run(warm_up, paths[0])  # u svakom procesu
            setup = time.perf_counter() - start
            times, result = measure(run_dask, paths)
        # Prekida skriptu ako se rezultati razlikuju.
        assert_frame_equal(result, expected, check_exact=False, rtol=1e-9)
        add_row("Dask", workers, setup, times)

    return pd.DataFrame(table)


def main() -> None:
    parser = argparse.ArgumentParser(description="Skaliranje pomoću Dask-a")
    parser.add_argument("--stores", type=int, default=N_STORES)
    parser.add_argument("--products", type=int, default=N_PRODUCTS)
    parser.add_argument("--days", type=int, default=N_DAYS)
    args = parser.parse_args()

    n_rows = args.stores * args.products * args.days
    print(f"Prodavnica: {args.stores}, proizvoda: {args.products}, dana: {args.days}")
    print(f"Redova:     {n_rows:,}")

    # Privremeni folder: Parquet fajlovi se na kraju sami brišu.
    with tempfile.TemporaryDirectory() as folder:
        start = time.perf_counter()
        write = partial(
            write_store, folder=Path(folder), n_products=args.products, n_days=args.days
        )
        with ProcessPoolExecutor(max_workers=max(WORKER_COUNTS)) as pool:
            paths = list(pool.map(write, range(1, args.stores + 1)))
        size_mb = sum(path.stat().st_size for path in paths) / 1e6
        elapsed = time.perf_counter() - start
        print(f"Na disku:   {size_mb:.0f} MB, napravljeno za {elapsed:.1f} s (ne ulazi u mjerenje)")

        table = compare(paths)

    print("\nSvi Dask rezultati su isti kao u jednom procesu.\n")
    print(table.to_string(index=False, float_format="%.2f"))

    RESULTS_DIR.mkdir(exist_ok=True)
    table.to_csv(RESULTS_DIR / "dask_scale.csv", index=False)
    print("\nSačuvano: results/dask_scale.csv")


if __name__ == "__main__":
    main()
