"""Grafici ubrzanja iz results/benchmark.csv i results/dask_scale.csv.

Prvo pokreni benchmark.py i dask_scale.py, jer oni prave te fajlove.
"""

from pathlib import Path

import matplotlib

matplotlib.use("Agg")  # crtamo samo u fajl, bez prozora
import matplotlib.pyplot as plt
import pandas as pd

RESULTS_DIR = Path(__file__).parent / "results"
TARGET = 5  # ubrzanje koje traži zadatak

BLUE = "#257de0"
INK = "#191919"
MUTED = "#666666"
GRID = "#e7e7e7"
# Bijela podloga iza broja, da ga linije u pozadini ne presijecaju.
LABEL_BOX = {"facecolor": "white", "edgecolor": "none", "pad": 1}

plt.rcParams.update(
    {
        "axes.edgecolor": "#c2c2c2",
        "axes.labelcolor": MUTED,
        "axes.spines.right": False,
        "axes.spines.top": False,
        "axes.axisbelow": True,
        "grid.color": GRID,
        "text.color": INK,
        "xtick.color": MUTED,
        "ytick.color": MUTED,
    }
)


def number(value: float) -> str:
    """Broj sa decimalnim zarezom: 1,7 ili 248."""
    return f"{value:.0f}" if value >= 10 else f"{value:.1f}".replace(".", ",")


def save(fig: plt.Figure, name: str) -> None:
    fig.savefig(RESULTS_DIR / name, dpi=150)
    plt.close(fig)
    print(f"Sačuvano: results/{name}")


def plot_versions(table: pd.DataFrame) -> None:
    """Jedan panel po veličini skupa, jedna traka po verziji."""
    faster = table[table["verzija"] != table["verzija"].iloc[0]]  # bez bazne, ona je 1x
    sizes = list(faster.groupby("redova"))

    fig, axes = plt.subplots(
        1, len(sizes), figsize=(10, 3.4), sharex=True, sharey=True, layout="constrained"
    )
    for ax, (n_rows, group) in zip(axes, sizes):
        # Traka polazi od 1x. Ulijevo od te linije verzija je sporija od bazne.
        ax.barh(group["verzija"], group["ubrzanje"] - 1, left=1, height=0.45, color=BLUE)
        for y, speedup in enumerate(group["ubrzanje"]):
            ax.annotate(
                f"{number(speedup)}x",
                (max(speedup, 1), y),
                xytext=(5, 0),
                textcoords="offset points",
                va="center",
                bbox=LABEL_BOX,
            )
        ax.axvline(1, color=MUTED, linewidth=1)
        ax.axvline(TARGET, color=MUTED, linewidth=1, linestyle=":", zorder=0)
        ax.set_title(f"{n_rows:,} redova".replace(",", "."), fontsize=10, loc="left")
        ax.set_xscale("log")
        ax.set_xlim(min(0.1, faster["ubrzanje"].min() / 2), faster["ubrzanje"].max() * 5)
        ax.xaxis.set_major_formatter(lambda x, _: f"{x:g}".replace(".", ",") + "x")
        ax.xaxis.set_minor_locator(plt.NullLocator())
        ax.grid(axis="x")
        ax.tick_params(length=0)
        ax.spines["left"].set_visible(False)
    axes[0].invert_yaxis()
    axes[0].tick_params(axis="y", labelcolor=INK)
    fig.suptitle("Ubrzanje u odnosu na čisti Python", x=0.01, ha="left", fontweight="bold")
    fig.supxlabel(
        f"Ubrzanje, logaritamska skala (puna linija: bazna verzija, tačkasta: cilj od {TARGET}x)",
        fontsize=9,
        color=MUTED,
    )
    save(fig, "speedup.png")


def plot_dask(table: pd.DataFrame) -> None:
    """Ubrzanje Dask-a po broju procesa, uz idealno (linearno) ubrzanje."""
    dask = table[table["verzija"] == "Dask"]
    workers = dask["procesa"]

    fig, ax = plt.subplots(figsize=(7, 4), layout="constrained")
    ax.plot(workers, workers, color=MUTED, linewidth=1, linestyle="--")
    ax.annotate(
        "idealno ubrzanje",
        (6, 6),
        xytext=(-8, 4),
        textcoords="offset points",
        ha="right",
        color=MUTED,
    )
    ax.axhline(1, color=MUTED, linewidth=1)
    ax.annotate(
        "jedan proces bez Dask-a",
        (workers.max(), 1),
        xytext=(0, -13),
        textcoords="offset points",
        ha="right",
        color=MUTED,
    )
    ax.plot(workers, dask["ubrzanje"], color=BLUE, linewidth=2, marker="o", markersize=8)
    for x, speedup in zip(workers, dask["ubrzanje"]):
        # Ispod 1x natpis ide ispod tačke, da ne pređe preko linije.
        offset = 9 if speedup >= 1 else -18
        ax.annotate(
            f"{number(speedup)}x",
            (x, speedup),
            xytext=(0, offset),
            textcoords="offset points",
            ha="center",
            bbox=LABEL_BOX,
        )
    ax.set_xticks(workers)
    ax.set_xlabel("Broj Dask procesa")
    ax.set_ylabel("Ubrzanje")
    ax.set_ylim(0, workers.max() + 0.5)
    ax.yaxis.set_major_formatter(lambda y, _: f"{y:g}x")
    ax.grid(axis="y")
    ax.tick_params(length=0)
    n_rows = f"{dask['redova'].iloc[0]:,}".replace(",", ".")
    ax.set_title(f"Dask u odnosu na jedan proces, {n_rows} redova", loc="left", fontweight="bold")
    save(fig, "dask_speedup.png")


def main() -> None:
    plot_versions(pd.read_csv(RESULTS_DIR / "benchmark.csv"))
    plot_dask(pd.read_csv(RESULTS_DIR / "dask_scale.csv"))


if __name__ == "__main__":
    main()
