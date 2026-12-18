"""Volatility-adjusted relative strength, cash when nothing qualifies.

A paper bot for the solana-bars-1h template (7 hourly symbols, 72-hour
final window, ranked by net PnL, prize only above buy-and-hold).

Every 12 scored bars it ranks the symbols by 24-hour momentum divided
by the standard deviation of their last 12 hourly returns -- strength
per unit of wiggle, so a calm climber outranks a violent one.  It holds
the top three that also pass two plain gates (24h momentum above
+0.5%, close above the 24-bar average), sized at up to 24% of equity
each (the harness weight cap is 25%).  Anything held that drops out of
that set is sold; if nothing qualifies, the bot sits in cash, which is
the whole point in a falling tape: buy-and-hold cannot.

Between rebalances an hourly stop sells a position worth 8% less than
its cost.  Rebalance buys only spend cash already on hand (sell
proceeds land next bar), and top-ups smaller than 2% of equity are
skipped so fees are not spent on noise.

Guardrail pacing: a run needs at least 8 trades.  The strict gates can
leave a quiet window under-traded, so from scored bar 36, if fewer
than 10 orders have been sent, the gates relax at rebalances to the
top two symbols with momentum above -2%, sized at 8% of equity --
small, deliberate trades for coverage, not conviction.

Paper money only.  Deterministic: no clock, no randomness, no network;
history is the bars the harness sends, warm-up included.
"""

import math
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "vendor"))

import makefun_bars  # noqa: E402

LOOKBACK = 24          # hours of momentum / average
VOL_BARS = 12          # hourly returns for the volatility estimate
TOP_K = 3
REBALANCE_EVERY = 12   # scored bars between rotations
MOM_MIN = 0.005        # 24h momentum gate
TARGET_BPS = 2400      # 24% of equity per name (cap is 25%)
STOP = 0.92            # sell at -8% versus cost
MIN_TOPUP_BPS = 200    # skip adjustments under 2% of equity
SLIPPAGE_BPS = 300
PACE_FROM_BAR = 36
PACE_ORDERS = 10
PACE_TARGET_BPS = 800  # 8% of equity for pacing trades

history = {}     # symbol -> [close, ...] in arrival order
orders_sent = 0


def _score(closes):
    """(vol-adjusted momentum, raw momentum, trend) or None if too short."""
    n = len(closes)
    lb = min(LOOKBACK, n - 1)
    if lb < 8 or closes[-1 - lb] <= 0:
        return None
    mom = closes[-1] / closes[-1 - lb] - 1.0
    window = closes[-min(LOOKBACK, n):]
    trend = closes[-1] / (sum(window) / len(window)) - 1.0
    rets = [closes[i] / closes[i - 1] - 1.0
            for i in range(max(1, n - VOL_BARS), n) if closes[i - 1] > 0]
    if len(rets) >= 4:
        mean = sum(rets) / len(rets)
        vol = math.sqrt(sum((r - mean) ** 2 for r in rets) / len(rets))
    else:
        vol = 0.01
    return mom / max(vol, 0.002), mom, trend


def on_batch(state, batch):
    global orders_sent
    for bar in batch["bars"]:
        history.setdefault(bar["symbol"], []).append(int(bar["c"]))
    if state.warming_up:
        return []
    scored = state.seq - state.warmup_bars
    caps = state.hello["caps"]
    min_notional = int(state.hello["fees"]["min_notional_quote_units"])
    orders = []

    def sell(symbol, qty):
        if len(orders) < caps["max_orders_per_bar"] and qty > 0:
            orders.append({"side": "sell", "symbol": symbol, "qty": qty,
                           "max_slippage_bps": SLIPPAGE_BPS})

    # Hourly stop, every bar.
    stopped = set()
    for symbol, held in list(state.positions.items()):
        if held.cost > 0 and state.value(symbol, held.qty) < held.cost * STOP:
            sell(symbol, held.qty)
            stopped.add(symbol)
    if scored % REBALANCE_EVERY != 0:
        orders_sent += len(orders)
        return orders

    ranked = []
    for symbol in state.symbols:
        closes = history.get(symbol, [])
        s = _score(closes)
        if s is not None:
            ranked.append((s[0], symbol, s[1], s[2]))
    ranked.sort(key=lambda x: (-x[0], x[1]))

    pacing = scored >= PACE_FROM_BAR and orders_sent < PACE_ORDERS
    if pacing:
        want = [sym for _, sym, mom, _ in ranked[:2] if mom > -0.02]
        target_bps = PACE_TARGET_BPS
    else:
        want = [sym for _, sym, mom, trend in ranked[:TOP_K]
                if mom > MOM_MIN and trend > 0]
        target_bps = TARGET_BPS

    for symbol, held in list(state.positions.items()):
        if symbol not in want and symbol not in stopped:
            sell(symbol, held.qty)

    cash = state.cash
    target = state.equity * target_bps // 10000
    min_topup = state.equity * MIN_TOPUP_BPS // 10000
    for symbol in want:
        if symbol in stopped:
            continue  # never re-buy a name the stop just sold this bar
        if len(orders) >= caps["max_orders_per_bar"]:
            break
        held = state.positions.get(symbol)
        current = state.value(symbol, held.qty) if held else 0
        add = target - current
        if held and add < min_topup:
            continue
        add = min(add, cash, state.weight_room(symbol))
        if add < max(min_notional, 1):
            continue
        orders.append({"side": "buy", "symbol": symbol,
                       "notional_quote_units": add,
                       "max_slippage_bps": SLIPPAGE_BPS})
        cash -= add
    orders_sent += len(orders)
    return orders


if __name__ == "__main__":
    makefun_bars.run(on_batch)
