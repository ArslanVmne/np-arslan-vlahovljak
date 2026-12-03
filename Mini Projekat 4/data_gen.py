"""Generator sintetičkih podataka o prodaji: prodavnica x proizvod x dan.

Svaka prodavnica ima svoj generator slučajnih brojeva izveden iz (seed, store_id).
Zato su podaci za jednu prodavnicu isti bez obzira na to koliko ih ukupno
pravimo i kojim redoslijedom. To će nam trebati kod Dask-a (faza 4).
"""

import argparse

import numpy as np
import pandas as pd

SEED = 42
START_DATE = "2023-01-01"  # nedjelja

# Osnovni skup za poređenje svih verzija (faze 1-3).
N_STORES = 20
N_PRODUCTS = 50
N_DAYS = 730

KEY_COLUMNS = ["store_id", "product_id", "date"]

# Množilac potražnje po danu u sedmici, od ponedjeljka do nedjelje.
WEEKDAY_FACTOR = np.array([0.85, 0.85, 0.90, 1.00, 1.20, 1.35, 0.85])
SPIKE_PROB = 0.004  # nagli skok prodaje (npr. neevidentirana akcija)
STOCKOUT_PROB = 0.004  # nema robe na stanju, pa je prodaja 0


def generate_store(
    store_id: int, n_products: int, n_days: int, seed: int = SEED
) -> pd.DataFrame:
    """Vrati dnevnu prodaju svih proizvoda u jednoj prodavnici."""
    # Osobine proizvoda su iste u svim prodavnicama. Prodavnice se broje od 1,
    # pa je nula slobodna za ovaj generator.
    product_rng = np.random.default_rng([seed, 0])
    # Lognormalna raspodjela: malo proizvoda se prodaje mnogo, većina malo.
    base_demand = product_rng.lognormal(mean=1.8, sigma=1.2, size=n_products)
    peak_day = product_rng.uniform(0, 365, size=n_products)

    rng = np.random.default_rng([seed, store_id])
    store_size = rng.lognormal(mean=0.0, sigma=0.35)
    yearly_trend = rng.normal(loc=0.03, scale=0.05, size=n_products)

    dates = pd.date_range(START_DATE, periods=n_days, freq="D")
    day = np.arange(n_days)
    weekly = WEEKDAY_FACTOR[dates.day_of_week.to_numpy()]
    # Oblik (n_products, n_days): jedan red po proizvodu, jedna kolona po danu.
    yearly = 1 + 0.25 * np.cos(2 * np.pi * (day - peak_day[:, None]) / 365)
    trend = 1 + yearly_trend[:, None] * day / 365
    expected = store_size * base_demand[:, None] * weekly * yearly * trend

    units = rng.poisson(np.clip(expected, 0, None))

    # Ubacujemo anomalije koje bi z-score trebalo da otkrije.
    event = rng.random(units.shape)
    spike_size = rng.uniform(3, 6, size=units.shape)
    is_spike = event < SPIKE_PROB
    is_stockout = event > 1 - STOCKOUT_PROB
    units = np.where(is_spike, np.ceil((units + 1) * spike_size), units)
    units = np.where(is_stockout, 0, units)

    return pd.DataFrame(
        {
            "store_id": np.full(n_products * n_days, store_id, dtype=np.int32),
            "product_id": np.repeat(np.arange(1, n_products + 1, dtype=np.int32), n_days),
            "date": np.tile(dates.to_numpy().astype("datetime64[ns]"), n_products),
            "units_sold": units.ravel().astype(np.int64),
        }
    )


def generate_sales(
    n_stores: int = N_STORES,
    n_products: int = N_PRODUCTS,
    n_days: int = N_DAYS,
    seed: int = SEED,
) -> pd.DataFrame:
    """Vrati cijeli skup, sortiran po prodavnici, proizvodu i datumu."""
    stores = [
        generate_store(store_id, n_products, n_days, seed)
        for store_id in range(1, n_stores + 1)
    ]
    return pd.concat(stores, ignore_index=True)


def validate_sales(df: pd.DataFrame) -> None:
    """Provjeri pretpostavke na koje se oslanjaju sve verzije funkcije.

    Redovi moraju biti sortirani, bez duplikata i bez preskočenih dana.
    Samo tada "prethodnih 30 redova" znači isto što i "prethodnih 30 dana".
    """
    if not pd.MultiIndex.from_frame(df[KEY_COLUMNS]).is_monotonic_increasing:
        raise ValueError("Podaci nisu sortirani po prodavnici, proizvodu i datumu.")
    gaps = df.groupby(["store_id", "product_id"])["date"].diff().dropna()
    if not (gaps == pd.Timedelta(days=1)).all():
        raise ValueError("Neka serija ima preskočen ili dupliran dan.")


def main() -> None:
    parser = argparse.ArgumentParser(description="Generator podataka o prodaji")
    parser.add_argument("--stores", type=int, default=N_STORES)
    parser.add_argument("--products", type=int, default=N_PRODUCTS)
    parser.add_argument("--days", type=int, default=N_DAYS)
    args = parser.parse_args()

    df = generate_sales(args.stores, args.products, args.days)
    validate_sales(df)

    print(f"Broj redova:    {len(df):,}")
    print(f"Memorija:       {df.memory_usage(deep=True).sum() / 1e6:.1f} MB")
    print(f"Ukupna prodaja: {df['units_sold'].sum():,}")
    # Isti otisak pri svakom pokretanju potvrđuje da seed radi.
    print(f"Otisak:         {pd.util.hash_pandas_object(df, index=False).sum():016x}")
    print("\nPrvih 5 redova:")
    print(df.head().to_string(index=False))
    print("\nOpis kolone units_sold:")
    print(df["units_sold"].describe().round(2).to_string())


if __name__ == "__main__":
    main()
