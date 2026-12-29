import pandas as pd
import pytest
from etf_mm import premium_bps, simulate_day, tracking_error


def frame(price, nav, index, dividend=0.0):
    return pd.DataFrame({"price": price, "nav": nav, "index": index, "dividend": dividend})


def test_premium():
    assert premium_bps(frame([100.1], [100.0], [1.0])).iloc[0] == pytest.approx(10)


def test_perfect_fund_has_no_tracking_error():
    assert tracking_error(frame([1] * 3, [100, 110, 99], [1000, 1100, 990])) == pytest.approx(0)


def test_dividend_is_not_a_tracking_error():
    df = frame([1] * 3, [100, 109, 109], [1000, 1100, 1100], [0, 1, 0])
    assert tracking_error(df) == pytest.approx(0)


def test_no_move_and_no_skew_leaves_only_the_spread():
    d = simulate_day(600, 0.0, skew_bps=0, hedge_cost_bps=0)
    assert d["market_pnl"] == 0
    trades = d["spread_pnl"] / (100 * 600 * 1e-4)      # 6 USD earned per 100-share trade
    assert trades == pytest.approx(round(trades))
    assert d["total_pnl"] == pytest.approx(d["spread_pnl"])


def test_hedging_reduces_pnl_risk():
    def risk(limit):
        return pd.Series([simulate_day(600, 0.01, skew_bps=0, hedge_limit=limit, seed=s)["market_pnl"]
                          for s in range(150)]).std()
    assert risk(300) < risk(5000)
