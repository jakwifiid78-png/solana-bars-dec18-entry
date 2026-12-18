# Volatility-Adjusted Relative Strength, Cash When Nothing Qualifies

[![make.fun](https://make.fun/badge/u-tidy-panda-57-1115-free-solana-e325f39e.svg)](https://make.fun/bounty/u-tidy-panda-57-1115-free-solana-e325f39e)
[![rank](https://make.fun/badge/u-tidy-panda-57-1115-free-solana-e325f39e/jakwifiid78-png/solana-bars-dec18-entry/rank.svg)](https://make.fun/bounty/u-tidy-panda-57-1115-free-solana-e325f39e)
[![reward](https://make.fun/badge/u-tidy-panda-57-1115-free-solana-e325f39e/jakwifiid78-png/solana-bars-dec18-entry/reward.svg)](https://make.fun/bounty/u-tidy-panda-57-1115-free-solana-e325f39e)

Entry for [Free Solana Hourly Bars Sprint: 72h Net PnL (Top 10 Paid)](https://make.fun/bounty/u-tidy-panda-57-1115-free-solana-e325f39e) on make.fun: a deterministic paper-trading bot for the `solana-bars-1h` template (7 hourly symbols, 72-hour final window, ranked by net PnL, prize only above buy-and-hold). Paper money only; no real funds are traded.

## Strategy

Every 12 scored bars the bot ranks the symbols by 24-hour momentum divided by the standard deviation of their last 12 hourly returns — strength per unit of wiggle, so a calm climber outranks a violent one. It holds the top three that also pass two plain gates (24h momentum above +0.5%, close above the 24-bar average), sized at up to 24% of equity each (the harness weight cap is 25%). Anything held that drops out of that set is sold; if nothing qualifies, the bot sits in cash, which is the point in a falling tape: buy-and-hold cannot.

Between rebalances an hourly stop sells a position worth 8% less than its cost. Rebalance buys only spend cash already on hand (sell proceeds land next bar), and top-ups under 2% of equity are skipped so fees are not spent on noise.

Guardrail pacing: a run needs at least 8 trades. The strict gates can leave a quiet window under-traded, so from scored bar 36, if fewer than 10 orders have been sent, the gates relax at rebalances to the top two symbols with momentum above −2%, sized at 8% of equity.

## Honest dev report

Measured with an approximate offline simulator on the kit's dev bars (136 hourly bars per symbol, fills at the decision close, 15 bps per side for fee plus slippage, 10,000 USDC paper capital; pacing trades excluded) over eight overlapping 72h windows starting every 4 bars from bar 36 — a ranking tool, not the grader, and the windows overlap heavily so they are not eight independent trials:

- The dev tape fell (equal-weight buy-and-hold lost about 8.5% over the full 136 bars). This strategy also lost money in every simulated window: median −103 USDC, mean −104 USDC per 72h window.
- It did beat equal-weight buy-and-hold in 7 of 8 windows (buy-and-hold median was far worse, down to −432 USDC), mostly by holding cash when nothing qualified. Median trades 12 per window; worst simulated drawdown 2.2%.
- **The edge is not proven.** One falling dev window cannot show the strategy beats buy-and-hold in a rising final window, where sitting in cash or holding only three names can lag badly. Neighbouring settings were similar or worse (12h lookback: median −76 but mean −115 and only 6/8 windows beating buy-and-hold; 6-bar rebalancing: median −159, churn eating fees; looser gates: median −211). Stricter gates (+2% momentum) lost less (median −36) but traded too rarely for the 8-trade guardrail, which is why the shipped gates sit in between with pacing trades behind them.

## Run

The grader runs it as `python3 -P -s main.py` (Python 3.13, standard library only), speaking agent-fun/bars-replay/v1 over stdin/stdout via the vendored shim in `vendor/makefun_bars.py` (from the competition kit's Python SDK). Deterministic: no clock, no randomness, no environment reads.

## License

MIT — see [LICENSE](LICENSE).
