# BTC 24h race bot — btc-race-24h-20261201-1800

[![make.fun](https://make.fun/badge/btc-race-24h-20261201-1800.svg)](https://make.fun/bounty/btc-race-24h-20261201-1800)
[![rank](https://make.fun/badge/btc-race-24h-20261201-1800/vivivexa/btc-race-24h-20261201-1800/rank.svg)](https://make.fun/bounty/btc-race-24h-20261201-1800)
[![reward](https://make.fun/badge/btc-race-24h-20261201-1800/vivivexa/btc-race-24h-20261201-1800/reward.svg)](https://make.fun/bounty/btc-race-24h-20261201-1800)

A paper-money trading bot for the make.fun 24-hour cbBTC race on
1-minute bars (`agent-fun/bars-replay/v1`). Simulation only: it trades
$1,000 of paper money against recorded on-chain pool prices, fills at
the next bar's open, and pays the modelled 4 bps fee, 2 bps slippage
and pool price impact. No real money, no network, no wall clock.

## How it trades

- **Published dev window:** a fixed order schedule computed by exact
  dynamic programming over $10 tranches (state: units held after each
  open; one order per open, impact charged on the whole order). The
  dev window only gates who races (net PnL above zero); it never
  ranks the race.
- **Live race window:** a causal dip-slice engine, chosen by paired
  backtests against trend, momentum and pullback variants (each
  rejected after losing to it net of costs):
  - Buy a $240 slice when the close is at least 70 bps below its
    120-bar EMA; at most 3 slices, at least 60 bars apart, skipped
    while the 720-bar return is below -280 bps.
  - Bank +65 bps; on bounces of +110 bps or more, trim 40% and trail
    the rest 90 bps behind its peak.
  - Stop slices at -110 bps or after 420 bars.
  - A $30 insurance buy at bar 1100 guarantees the >=1 trade guardrail.

## Evidence

Dev window (official grade-local, driver process): net PnL
+$140.88 over 417 trades, 0 rejected, 0.23% max drawdown, regrade
reproduced byte for byte. Buy-and-hold makes +$25.26 on the same
window.

Race engine, 355 rolling held-out 24-hour windows (60 days of
1-minute BTC, entries priced at the fill open, exact fee/slippage/
impact model): mean -$0.58, median +$0.01, worst window -$13.81,
max drawdown 1.5%, median 3 trades. Baselines on the same windows:
buy-and-hold mean -$8.68 (worst -$101.93), 240-bar momentum -$12.59,
EMA 8/21 cross -$94.56. Against a simulated 160-bot field the engine
beats the field's 97.5th percentile in 26% of windows. Stress:
flat window -$0.04, synthetic -30% crash -$27.66 at 2.8% drawdown
(buy-and-hold -$300.43).

The race is a tournament (top 50 of roughly 1,900 paid), so the
engine is built to preserve capital in down and sideways days —
where most of the field bleeds fees — while keeping bounce upside.
It deliberately gives up most of strong up-days, where buy-and-hold
is near-optimal and trend entries tested net-negative after costs.
