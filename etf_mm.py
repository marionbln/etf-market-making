"""Mini ETF desk tool on SPY: premium to NAV, tracking error, market-making simulation, daily report.

python etf_mm.py          real public data (Yahoo Finance prices, State Street NAV history)
python etf_mm.py --demo   random data, works offline
"""
import sys
import numpy as np
import pandas as pd

NAV_URL = ("https://www.ssga.com/us/en/intermediary/library-content/products/"
           "fund-data/etfs/us/navhist-us-en-spy.xlsx")
FUTURE_SIZE = 50        # 1 Micro E-mini S&P 500 future is worth about 50 SPY shares
MINUTES = 390           # one US trading day


# ---------- 1. Data: one row per day with price, nav, dividend, index ----------
def load_real(days=250):
    import yfinance as yf
    spy = yf.Ticker("SPY").history(period="2y", auto_adjust=False)
    index = yf.Ticker("^SP500TR").history(period="2y")["Close"]   # S&P 500 with dividends
    for s in (spy, index):
        s.index = s.index.tz_localize(None).normalize()
    raw = pd.read_excel(NAV_URL, header=None)
    top = raw.index[raw[0].astype(str).str.strip() == "Date"][0]  # skip the title rows
    nav = raw.iloc[top + 1:, :2].set_axis(["date", "nav"], axis=1)
    nav["date"] = pd.to_datetime(nav["date"], errors="coerce")
    nav = nav.dropna().set_index("date")["nav"].astype(float)
    df = pd.DataFrame({"price": spy["Close"], "nav": nav,
                       "dividend": spy["Dividends"], "index": index})
    return df.dropna().tail(days)


def load_demo(days=250, seed=0):
    rng = np.random.default_rng(seed)
    r = rng.normal(0.0004, 0.01, days)
    nav = 600 * np.cumprod(1 + r + rng.normal(0, 0.00003, days))
    return pd.DataFrame({"price": nav * (1 + rng.normal(0, 0.0003, days)), "nav": nav,
                         "dividend": 0.0, "index": 6000 * np.cumprod(1 + r)},
                        index=pd.bdate_range("2026-01-01", periods=days))


# ---------- 2. Premium / discount and tracking ----------
def premium_bps(df):
    """Positive = the ETF trades above the value of its basket."""
    return (df["price"] / df["nav"] - 1) * 1e4


def tracking_error(df):
    """Yearly volatility of (fund return - index return), dividends included."""
    fund = (df["nav"] + df["dividend"]) / df["nav"].shift(1) - 1
    return (fund - df["index"].pct_change()).std() * np.sqrt(252)


# ---------- 3. Market maker, one day, one step per minute ----------
def simulate_day(start, daily_vol, half_spread_bps=1.0, skew_bps=0.5, lot=100,
                 trade_prob=0.6, hedge_limit=500, hedge_cost_bps=0.2, seed=0):
    rng = np.random.default_rng(seed)
    fair, shares, futures = start, 0, 0
    spread_pnl = market_pnl = hedge_cost = 0.0
    max_net = 0
    for _ in range(MINUTES):
        # a) the market moves: we gain or lose on what we still hold
        new_fair = fair * (1 + rng.normal(0, daily_vol / np.sqrt(MINUTES)))
        market_pnl += (shares + futures * FUTURE_SIZE) * (new_fair - fair)
        fair = new_fair
        # b) we quote around fair value, lower when we are long so that we sell more
        net = shares + futures * FUTURE_SIZE
        centre = fair * (1 - skew_bps / 1e4 * net / hedge_limit)
        bid = centre - fair * half_spread_bps / 1e4
        ask = centre + fair * half_spread_bps / 1e4
        # c) a client may trade; a better price for him makes his side more likely
        if rng.random() < trade_prob:
            client_buys = rng.random() < np.clip(0.5 + 0.3 * net / hedge_limit, 0.1, 0.9)
            if client_buys:
                shares -= lot
                spread_pnl += lot * (ask - fair)
            else:
                shares += lot
                spread_pnl += lot * (fair - bid)
        # d) too much risk: hedge with futures
        net = shares + futures * FUTURE_SIZE
        max_net = max(max_net, abs(net))
        if abs(net) >= hedge_limit:
            n = -int(net / FUTURE_SIZE)
            futures += n
            hedge_cost += abs(n) * FUTURE_SIZE * fair * hedge_cost_bps / 1e4
    net = shares + futures * FUTURE_SIZE
    return {"spread_pnl": spread_pnl, "market_pnl": market_pnl, "hedge_cost": -hedge_cost,
            "total_pnl": spread_pnl + market_pnl - hedge_cost,
            "max_net_shares": max_net, "end_net_shares": net,
            "var_99": 2.33 * daily_vol * abs(net) * fair}   # 1-day 99% loss on what is left


# ---------- 4. Daily report ----------
def report(df, days=10):
    vol = df["price"].pct_change().rolling(20).std()
    rows = {d.date(): simulate_day(df.at[d, "price"], vol[d], seed=i)
            for i, d in enumerate(df.index[-days:])}
    pnl = pd.DataFrame(rows).T.round(0).astype(int)
    prem = premium_bps(df)
    return "\n".join([
        f"ETF DESK REPORT - SPY - {df.index[-1].date()}",
        f"Price {df['price'].iloc[-1]:.2f} | NAV {df['nav'].iloc[-1]:.2f} | premium {prem.iloc[-1]:+.1f} bps",
        f"Premium over {len(df)} days: average {prem.mean():+.1f} bps, largest {prem.abs().max():.1f} bps",
        f"Tracking error: {tracking_error(df):.3%} per year", "",
        f"Simulated market making, last {days} days (USD, simulated clients):",
        pnl.to_string(), "",
        f"Total {pnl['total_pnl'].sum():,} USD | worst day {pnl['total_pnl'].min():,} USD"])


if __name__ == "__main__":
    demo = "--demo" in sys.argv
    text = ("*** DEMO: RANDOM DATA ***\n" if demo else "") + report(load_demo() if demo else load_real())
    print(text)
    open("report.txt", "w").write(text)
