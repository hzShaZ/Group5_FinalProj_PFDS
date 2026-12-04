import numpy as np
import pytest

from foodprices.analysis import food_inflation
from foodprices.numeric import bootstrap_median, inflation_uncertainty
from test_analysis import frame, year


def test_bootstrap_median_matches_numpy_and_brackets_it():
    median, low, high = bootstrap_median([1, 2, 3, 4, 100])
    assert median == 3
    assert 1 <= low <= median <= high <= 100


def test_identical_values_have_no_spread():
    assert bootstrap_median([7.0] * 12) == (7.0, 7.0, 7.0)


def test_same_seed_gives_same_range_and_blanks_are_masked():
    values = [1.0, 5.0, np.nan, 9.0, 12.0]
    assert bootstrap_median(values) == bootstrap_median([1.0, 5.0, 9.0, 12.0])


def test_nothing_to_resample_is_an_error():
    with pytest.raises(ValueError, match="no values"):
        bootstrap_median([np.nan])


def test_resampled_medians_agree_with_a_plain_loop():
    values = np.arange(1.0, 22.0)
    rng = np.random.default_rng(3)
    picks = rng.integers(0, values.size, size=(500, values.size))
    looped = [np.median([values[i] for i in row]) for row in picks]
    _, low, high = bootstrap_median(values, draws=500, seed=3)
    assert (low, high) == pytest.approx(tuple(np.quantile(looped, [0.025, 0.975])))


def test_uncertainty_keeps_the_published_pandas_figure():
    df = frame(year(1, 2021, 100), year(1, 2025, 110), year(2, 2021, 100), year(2, 2025, 130),
               year(3, 2021, 100), year(3, 2025, 150))
    foods = food_inflation(df, min_markets=1)["foods"]
    row = inflation_uncertainty(df, foods).iloc[0]
    assert row["markets"] == 3
    assert row["change_pct"] == pytest.approx(foods["change_pct"].iloc[0])
    assert row["low_pct"] == pytest.approx(10.0)
    assert row["high_pct"] == pytest.approx(50.0)
