"""De-risking momentum bot for the hourly Solana bars replay.

Idea, in one paragraph: start fully invested in a tilted basket of all
seven symbols so an immediate rally is not missed, then, once six hourly
closes exist, re-examine the book every four bars.  Each symbol gets a
score blending its six-hour and three-hour returns with a volatility
penalty.  Only the three best scores keep a target weight (22% of equity
when the score is positive, a reduced 10% when it is only mildly
negative, nothing otherwise); everything above target is sold.  Cash
raised that way is only put back to work on a genuinely strong signal
(score above 2%), because in the development window buying ordinary
bounces back was a reliable way to pay fees for the privilege of losing
money more slowly.  The result is a bot that behaves like buy-and-hold
in a broad rally, concentrates into the leaders, and steps aside into
cash when the tape turns down.

Everything is deterministic: no clock, no randomness, no network, and
ties in the ranking break by symbol name.
"""

import math
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "vendor"))
import makefun_bars

# Opening basket weights (fraction of starting equity).  SOL and WETH are
# the steadiest legs, the memecoins get the smallest slices, and no leg
# approaches the 25% single-symbol cap.
OPENING_WEIGHTS = {
    "SOL": 0.20,
    "WETH": 0.20,
    "JITOSOL": 0.15,
    "RAY": 0.15,
    "WIF": 0.10,
    "POPCAT": 0.10,
    "FARTCOIN": 0.10,
}

LOOKBACK = 6            # hourly closes needed before the first review
REVIEW_EVERY = 4        # bars between portfolio reviews
KEEP = 3                # how many symbols may keep a target weight
STRONG_TARGET = 0.22    # target weight for a positive score
WEAK_TARGET = 0.10      # target weight for a mildly negative score
WEAK_FLOOR = -0.01      # below this score the target is zero
REBUY_SCORE = 0.02      # cash only returns above this score
DRIFT_BAND = 0.02       # ignore gaps smaller than 2% of equity
SLIPPAGE_BPS = 500      # generous bound; pool depth makes impact tiny
MIN_NOTIONAL = 1_000_000  # one USDC in quote units, the harness floor

closes = {}
last_bar_time = {}
opened = False


def score_for(history):
    """Blend 6h/3h returns, penalised by hourly volatility."""
    six_hour = history[-1] / history[-1 - LOOKBACK] - 1.0
    three_hour = history[-1] / history[-4] - 1.0
    steps = [
        math.log(history[i] / history[i - 1])
        for i in range(len(history) - LOOKBACK, len(history))
    ]
    volatility = math.sqrt(sum(step * step for step in steps) / len(steps))
    return 0.6 * six_hour + 0.4 * three_hour - 0.5 * volatility


def opening_orders(state):
    orders = []
    for symbol in sorted(OPENING_WEIGHTS):
        if state.close(symbol) is None:
            continue
        spend = int(state.equity * OPENING_WEIGHTS[symbol])
        spend = min(spend, state.weight_room(symbol), state.cash)
        if spend >= MIN_NOTIONAL:
            orders.append(
                {
                    "side": "buy",
                    "symbol": symbol,
                    "notional_quote_units": spend,
                    "max_slippage_bps": SLIPPAGE_BPS,
                }
            )
    return orders


def review_orders(state):
    scored = []
    for symbol, history in closes.items():
        if len(history) > LOOKBACK:
            scored.append((score_for(history), symbol))
    if len(scored) < KEEP:
        return []
    # Best score first; symbol name breaks ties deterministically.
    scored.sort(key=lambda pair: (-pair[0], pair[1]))

    targets = {}
    for rank, (score, symbol) in enumerate(scored):
        if rank >= KEEP:
            targets[symbol] = 0.0
        elif score > 0:
            targets[symbol] = STRONG_TARGET
        elif score > WEAK_FLOOR:
            targets[symbol] = WEAK_TARGET
        else:
            targets[symbol] = 0.0

    orders = []
    band = DRIFT_BAND * state.equity
    # Sells first: trim or exit anything above its target weight.
    for symbol in sorted(targets):
        holding = state.positions.get(symbol)
        if holding is None or holding.qty <= 0:
            continue
        value = state.value(symbol, holding.qty)
        excess = value - targets[symbol] * state.equity
        if value > 0 and excess > band:
            sell_qty = int(holding.qty * excess / value)
            if sell_qty > 0:
                orders.append(
                    {
                        "side": "sell",
                        "symbol": symbol,
                        "qty": sell_qty,
                        "max_slippage_bps": SLIPPAGE_BPS,
                    }
                )
    # Buys only on a strong signal, and only up to the target weight.
    # A sell in this same reply never funds a buy, so cap by cash on hand.
    cash_left = state.cash
    for score, symbol in scored[:KEEP]:
        if score <= REBUY_SCORE:
            continue
        holding = state.positions.get(symbol)
        value = state.value(symbol, holding.qty) if holding else 0
        gap = targets[symbol] * state.equity - value
        if gap <= band:
            continue
        spend = int(min(gap, cash_left, state.weight_room(symbol)))
        if spend >= MIN_NOTIONAL:
            orders.append(
                {
                    "side": "buy",
                    "symbol": symbol,
                    "notional_quote_units": spend,
                    "max_slippage_bps": SLIPPAGE_BPS,
                }
            )
            cash_left -= spend
    return orders


def on_batch(state, batch):
    global opened
    for bar in batch["bars"]:
        symbol = bar["symbol"]
        # A repeated or out-of-order bar must not corrupt the history the
        # scores are computed from; only strictly newer closes count.
        if bar["t"] > last_bar_time.get(symbol, -1):
            last_bar_time[symbol] = bar["t"]
            closes.setdefault(symbol, []).append(int(bar["c"]))
    if state.warming_up:
        return []
    trading_seq = state.seq - state.warmup_bars
    if not opened:
        opened = True
        orders = opening_orders(state)
    elif trading_seq < LOOKBACK:
        return []
    elif (trading_seq - LOOKBACK) % REVIEW_EVERY != 0:
        return []
    else:
        orders = review_orders(state)
    # Never hand the harness more orders than its per-bar cap allows;
    # sells were built first, so truncation keeps the de-risking leg.
    return orders[: state.hello["caps"]["max_orders_per_bar"]]


if __name__ == "__main__":
    makefun_bars.run(on_batch)
