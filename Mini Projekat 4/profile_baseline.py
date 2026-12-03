"""Faza 2: profilisanje bazne funkcije.

1. timeit za cijelu funkciju: koliko zaista traje (medijana više ponavljanja).
2. timeit za pojedinačne pozive: kako cijena poziva zavisi od dužine prozora.
3. cProfile: kako se vrijeme raspoređuje po funkcijama.

cProfile usporava program jer bilježi svaki poziv funkcije. Zato iz njega čitamo
raspodjelu i broj poziva, a stvarno vrijeme uzimamo iz timeit-a.
"""

import cProfile
import io
import pstats
import statistics
import timeit
from pathlib import Path

import pandas as pd

from baseline import (
    LONG_WINDOW,
    SHORT_WINDOW,
    compute_demand_features,
    trailing_mean,
    trailing_std,
)
from data_gen import generate_sales, validate_sales

REPEATS = 5
CALLS = 200_000  # broj poziva u jednom mjerenju male funkcije
TOP_FUNCTIONS = 10
RESULTS_DIR = Path(__file__).parent / "results"


def time_whole_function(df: pd.DataFrame) -> str:
    """Izmjeri cijelu baznu funkciju, bez profajlera."""
    times = timeit.repeat(lambda: compute_demand_features(df), number=1, repeat=REPEATS)
    return "\n".join(
        [
            f"1) timeit: cijela funkcija, {len(df):,} redova, {REPEATS} ponavljanja",
            "   pojedinačno: " + ", ".join(f"{t:.3f}" for t in times) + " s",
            f"   medijana:    {statistics.median(times):.3f} s",
            f"   min / max:   {min(times):.3f} / {max(times):.3f} s",
        ]
    )


def time_single_calls(df: pd.DataFrame) -> str:
    """Izmjeri po jedan poziv pomoćnih funkcija, sa prozorom od 7 i od 30 dana."""
    values = df["units_sold"].head(100).tolist()
    end = 50  # dovoljno istorije za oba prozora
    mean = trailing_mean(values, end, LONG_WINDOW)
    calls = {
        f"trailing_mean, {SHORT_WINDOW} dana": lambda: trailing_mean(values, end, SHORT_WINDOW),
        f"trailing_mean, {LONG_WINDOW} dana": lambda: trailing_mean(values, end, LONG_WINDOW),
        f"trailing_std, {LONG_WINDOW} dana": lambda: trailing_std(values, end, LONG_WINDOW, mean),
    }
    lines = [f"2) timeit: jedan poziv, medijana {REPEATS} mjerenja po {CALLS:,} poziva"]
    for name, call in calls.items():
        times = timeit.repeat(call, number=CALLS, repeat=REPEATS)
        lines.append(f"   {name:<24}{statistics.median(times) / CALLS * 1e6:6.3f} µs")
    return "\n".join(lines)


def profile_by_function(df: pd.DataFrame) -> str:
    """Pokreni cProfile, sačuvaj .prof za snakeviz i vrati tabelu kao tekst."""
    profiler = cProfile.Profile()
    profiler.enable()
    compute_demand_features(df)
    profiler.disable()
    profiler.dump_stats(RESULTS_DIR / "profile_baseline.prof")

    buffer = io.StringIO()
    stats = pstats.Stats(profiler, stream=buffer)
    # tottime je vrijeme u samoj funkciji, bez funkcija koje ona poziva.
    stats.strip_dirs().sort_stats("tottime").print_stats(TOP_FUNCTIONS)
    return "3) cProfile: sortirano po tottime\n" + buffer.getvalue().rstrip()


def main() -> None:
    RESULTS_DIR.mkdir(exist_ok=True)
    df = generate_sales()
    validate_sales(df)

    sections = []
    for step in (time_whole_function, time_single_calls, profile_by_function):
        sections.append(step(df))
        print(sections[-1] + "\n", flush=True)

    report = RESULTS_DIR / "profile_baseline.txt"
    report.write_text("\n\n".join(sections) + "\n", encoding="utf-8")
    print(f"Sačuvano: results/{report.name} i results/profile_baseline.prof")


if __name__ == "__main__":
    main()
