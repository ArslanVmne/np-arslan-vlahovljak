"""Svaka ubrzana verzija mora dati isti rezultat kao bazna.

Pokretanje iz foldera projekta: python -m pytest -v
"""

import numpy as np
import pandas as pd
import pytest
from pandas.testing import assert_frame_equal

import baseline
import optimized_mp
import optimized_numba
import optimized_numpy
from data_gen import generate_sales, validate_sales

VERSIONS = [optimized_numpy, optimized_numba, optimized_mp]


def module_name(module) -> str:
    return module.__name__


def make_series(store_id: int, product_id: int, units: list[int]) -> pd.DataFrame:
    return pd.DataFrame(
        {
            "store_id": np.full(len(units), store_id, dtype=np.int32),
            "product_id": np.full(len(units), product_id, dtype=np.int32),
            "date": pd.date_range("2023-01-01", periods=len(units), freq="D"),
            "units_sold": np.array(units, dtype=np.int64),
        }
    )


def assert_same_result(result: pd.DataFrame, expected: pd.DataFrame) -> None:
    """Iste kolone, tipovi i indeks, NaN na istim mjestima, float uz toleranciju 1e-9."""
    assert_frame_equal(result, expected, check_exact=False, rtol=1e-9, atol=1e-9)


@pytest.fixture(scope="module")
def sales() -> pd.DataFrame:
    """Osnovni skup od 730.000 redova, isti kao u mjerenjima."""
    df = generate_sales()
    validate_sales(df)
    return df


@pytest.fixture(scope="module")
def sales_expected(sales) -> pd.DataFrame:
    return baseline.compute_demand_features(sales)


@pytest.fixture
def edge_cases() -> pd.DataFrame:
    """Slučajevi kojih u osnovnom skupu nema."""
    rng = np.random.default_rng(0)
    df = pd.concat(
        [
            make_series(1, 1, [5] * 40 + [50] + [5] * 40),  # devijacija 0, pa skok
            make_series(1, 2, [0] * 35),  # proizvod se ne prodaje
            make_series(1, 3, [1000] * 5),  # kraća od oba prozora
            make_series(2, 3, [1, 2, 3] * 5),  # isti proizvod, druga prodavnica
            make_series(2, 4, list(range(30))),  # tačno 30 dana: nema nijedan ma_30
            make_series(2, 5, list(range(31))),  # 31 dan: tačno jedan ma_30
            make_series(3, 1, rng.poisson(1_000_000, size=100).tolist()),  # velike vrijednosti
        ]
    )
    df.index = np.arange(len(df)) + 1000  # indeks ne mora da počinje od 0
    validate_sales(df)
    return df


@pytest.mark.parametrize("version", VERSIONS, ids=module_name)
def test_same_as_baseline_on_sales(version, sales, sales_expected):
    assert_same_result(version.compute_demand_features(sales), sales_expected)


@pytest.mark.parametrize("version", VERSIONS, ids=module_name)
def test_same_as_baseline_on_edge_cases(version, edge_cases):
    original = edge_cases.copy()
    expected = baseline.compute_demand_features(edge_cases)
    assert_same_result(version.compute_demand_features(edge_cases), expected)
    assert_frame_equal(edge_cases, original)  # ulaz je ostao nepromijenjen


@pytest.mark.parametrize("version", [baseline, *VERSIONS], ids=module_name)
def test_hand_calculated_values(version):
    """Provjera bez oslanjanja na baznu verziju: i ona mora da prođe."""
    # 15 puta 0 i 15 puta 2: prosjek 1, varijansa 30/29. Zatim 10, pa 1.
    df = make_series(1, 1, [0, 2] * 15 + [10, 1])
    result = version.compute_demand_features(df)

    assert result["ma_7"].isna().sum() == 7
    assert result["ma_30"].isna().sum() == 30
    assert result["zscore"].isna().sum() == 30
    assert result["ma_7"].iloc[7] == pytest.approx(6 / 7)  # 0 2 0 2 0 2 0
    assert result["ma_30"].iloc[30] == pytest.approx(1.0)  # bez današnje desetke
    assert result["zscore"].iloc[30] == pytest.approx(9 / np.sqrt(30 / 29))
    assert result["is_anomaly"].tolist() == [False] * 30 + [True, False]


@pytest.mark.parametrize("version", [baseline, *VERSIONS], ids=module_name)
def test_zero_deviation_gives_nan(version):
    """Poslije 30 istih vrijednosti z-score nije definisan, čak ni kad prodaja skoči."""
    result = version.compute_demand_features(make_series(1, 1, [5] * 30 + [50]))
    assert result["ma_30"].iloc[30] == 5.0
    assert np.isnan(result["zscore"].iloc[30])
    assert not result["is_anomaly"].iloc[30]
