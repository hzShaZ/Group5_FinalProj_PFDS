import logging

from foodprices.benchmark import compare, spike_flags_loop
from foodprices.cleaning import spike_flag
from foodprices.pipeline import load
from test_quality import sample


def test_loop_and_vectorised_spike_flags_agree():
    df = sample().assign(date=lambda d: d["date"])
    assert spike_flags_loop(df).tolist() == spike_flag(df).tolist() == [False, False, True]
    table = compare(df, repeats=1)
    assert table["same_result"].all()
    assert set(table["method"]) == {"pandas transform (used)", "Python loop over groups"}


def test_loading_is_logged(caplog):
    with caplog.at_level(logging.INFO, logger="foodprices"):
        load()
    assert "247,458 price rows" in caplog.text
