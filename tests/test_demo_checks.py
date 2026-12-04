from foodprices.acquisition import sha256
from foodprices.demo_checks import run_checks
from foodprices.pipeline import RAW


def test_live_checks_catch_bad_inputs_and_leave_the_data_alone():
    before = sha256(RAW / "wfp_markets_phl.csv")
    results = run_checks()
    assert [r["caught"] for r in results] == [True, True, True]
    assert sha256(RAW / "wfp_markets_phl.csv") == before
