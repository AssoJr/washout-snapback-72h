"""Washout Snapback 72h: patient dip-buying with a momentum insurance sleeve.

Own strategy, written for the Solana 1H bars replay (7 symbols, hourly,
long-only, 25% max weight, 72 scored bars after warm-up).

Idea, from walk-forward testing on the published dev window split into
overlapping 72h windows (never fitted to one window):
- Most hourly crypto moves in a 72h window are noise; momentum rotation
  churned fees and lost in every dev window we tested.
- What paid was buying *washouts*: a symbol down >=4% from its 24h high
  with RSI(7) <= 25 that has just printed its first up bar, or down >=5%
  in 24h and already bouncing over 3 bars. Full 25% weight, because the
  cap is the binding constraint and half-measures dilute the snapback.
- Exits are mechanical: -6% stop, +5% take-profit, trailing exit once
  up >=3.75% and 2.5% off the peak, 36h time stop.
- Insurance sleeve: if breadth is strong (>=4 of 7 up over 12h) and a
  symbol is up >=3% over 12h with EMA6>EMA18, take an 18% momentum
  position so a straight rally does not leave us in cash behind
  buy-and-hold. In the falling dev windows this sleeve almost never
  fired, which is the point.
- Cash is a position: no signal, no trade. A late guard makes a few
  small relative-strength trades only if the 8-trade minimum is at risk.
"""

import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "vendor"))
import makefun_bars

HISTORY = {}      # symbol -> [close, ...] as floats (relative units)
ENTRY = {}        # symbol -> [entry_seq, peak_close]
ORDERS_MADE = 0
SCORED_SEEN = 0


def rsi(closes, n=7):
    if len(closes) < n + 1:
        return 50.0
    gains = losses = 0.0
    for a, b in zip(closes[-n - 1:-1], closes[-n:]):
        d = b - a
        gains += max(d, 0.0)
        losses += max(-d, 0.0)
    if losses == 0:
        return 100.0
    return 100.0 - 100.0 / (1.0 + gains / losses)


def ema(closes, n):
    k = 2.0 / (n + 1)
    value = closes[0]
    for c in closes[1:]:
        value += k * (c - value)
    return value


def features(closes):
    price = closes[-1]
    return {
        "price": price,
        "dd24": price / max(closes[-24:]) - 1.0 if len(closes) >= 6 else 0.0,
        "rsi7": rsi(closes, 7),
        "ret1": price / closes[-2] - 1.0 if len(closes) >= 2 else 0.0,
        "ret3": price / closes[-4] - 1.0 if len(closes) >= 4 else 0.0,
        "ret6": price / closes[-7] - 1.0 if len(closes) >= 7 else 0.0,
        "ret12": price / closes[-13] - 1.0 if len(closes) >= 13 else 0.0,
        "ret24": price / closes[-25] - 1.0 if len(closes) >= 25 else 0.0,
        "ema_gap": ema(closes, 6) / ema(closes, 18) - 1.0 if len(closes) >= 18 else 0.0,
    }


def on_batch(state, batch):
    global ORDERS_MADE, SCORED_SEEN
    for bar in batch["bars"]:
        HISTORY.setdefault(bar["symbol"], []).append(float(bar["c"]))
    if state.warming_up:
        return []
    SCORED_SEEN += 1
    # 72 scored bars in this template; stay causal if it ever differs.
    remaining = max(0, 72 - SCORED_SEEN)

    symbols = list(state.symbols)
    feat = {s: features(HISTORY[s]) for s in symbols if HISTORY.get(s)}
    orders = []

    # --- exits -----------------------------------------------------------
    selling = set()
    for symbol, holding in list(state.positions.items()):
        if symbol not in feat:
            continue
        price = feat[symbol]["price"]
        entry_seq, peak = ENTRY.get(symbol, (state.seq, price))
        peak = max(peak, price)
        ENTRY[symbol] = (entry_seq, peak)
        value = state.value(symbol, holding.qty)
        ret = value / holding.cost - 1.0 if holding.cost else 0.0
        age = state.seq - entry_seq
        if (
            ret <= -0.06
            or ret >= 0.05
            or (ret >= 0.0375 and price / peak - 1.0 <= -0.025)
            or age >= 36
        ):
            orders.append({
                "side": "sell",
                "symbol": symbol,
                "qty": holding.qty,
                "max_slippage_bps": 300,
            })
            selling.add(symbol)
    for symbol in list(ENTRY):
        if symbol not in state.positions:
            del ENTRY[symbol]

    # --- entries ---------------------------------------------------------
    breadth = sum(1 for s in feat if feat[s]["ret12"] > 0)
    candidates = []
    for symbol in symbols:
        if symbol in state.positions or symbol not in feat:
            continue
        f = feat[symbol]
        dip = f["dd24"] <= -0.04 and f["rsi7"] <= 25 and f["ret1"] >= 0.002
        washout = f["ret24"] <= -0.05 and f["ret3"] >= 0.0
        momentum = (
            breadth >= 4
            and f["ret12"] >= 0.03
            and f["ret3"] > 0
            and f["ema_gap"] > 0
            and f["rsi7"] < 72
        )
        if dip or washout:
            candidates.append((100.0 - f["dd24"] * 100.0, symbol, 0.25))
        elif momentum:
            candidates.append((f["ret12"] * 100.0 + f["ret3"] * 50.0, symbol, 0.18))
    candidates.sort(reverse=True)

    room = 6 - len([s for s in state.positions if s not in selling])
    spendable = int(state.cash * 0.98)
    if remaining > 2:
        for _score, symbol, weight in candidates[:max(room, 0)]:
            # Keep a little cash back late so the minimum-trades guard
            # can still fire if almost nothing has traded.
            if remaining <= 20 and ORDERS_MADE + len(orders) < 6:
                weight = min(weight, 0.22)
            amount = min(int(state.equity * weight), spendable, state.weight_room(symbol))
            if amount >= 50_000_000:  # $50 in micro-USDC
                orders.append({
                    "side": "buy",
                    "symbol": symbol,
                    "notional_quote_units": amount,
                    "max_slippage_bps": 300,
                })
                spendable -= amount
                ENTRY.setdefault(symbol, (state.seq + 1, feat[symbol]["price"]))

    # --- minimum-trades guard (small, late, only if needed) --------------
    if remaining <= 8 and ORDERS_MADE + len(orders) < 8 and remaining > 2:
        ranked = sorted(feat, key=lambda s: -feat[s]["ret6"])
        for symbol in ranked:
            if symbol not in state.positions and symbol not in selling:
                amount = min(int(state.equity * 0.05), spendable, state.weight_room(symbol))
                if amount >= 50_000_000:
                    orders.append({
                        "side": "buy",
                        "symbol": symbol,
                        "notional_quote_units": amount,
                        "max_slippage_bps": 300,
                    })
                    ENTRY.setdefault(symbol, (state.seq + 1, feat[symbol]["price"]))
                break

    ORDERS_MADE += len(orders)
    return orders


if __name__ == "__main__":
    makefun_bars.run(on_batch)
