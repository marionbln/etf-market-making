# ETF Market-Making Simulator

A small Python tool on SPY (S&P 500 ETF), in one file:

1. **Premium / discount**: ETF price against its net asset value (NAV), in basis points
2. **Tracking error**: yearly volatility of fund return minus index return, dividends included
3. **Market-maker simulation**: bid-ask quotes, inventory, hedge with index futures, P&L
4. **Daily report**: spread P&L, market P&L, hedge cost, inventory and 99% VaR

```
pip install -r requirements.txt
python etf_mm.py          # public data: Yahoo Finance prices, State Street NAV history
python etf_mm.py --demo   # random data, works offline
python -m pytest -q       # 5 tests
```

## How the simulation works

Each minute the fair value moves at random, using SPY's recent volatility. The desk quotes
1 bp on each side and shifts its quotes down when it is long, up when it is short.
A client may buy or sell 100 shares. When the net position reaches 500 shares, it is hedged
with Micro E-mini futures (about 50 SPY shares each).

`total P&L = spread earned + gain or loss on the open position - hedge cost`

## Limits

- Clients are simulated: the P&L shows the mechanism, it is not a trading result.
- The future moves exactly like the ETF (no basis), and nobody trades on better information.
- Closing price and NAV are not always struck at the same second, which adds noise to the premium.

Written with the help of Claude (AI).
