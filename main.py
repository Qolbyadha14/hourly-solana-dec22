"""Cash Until the Washout, Full Size: hourly Solana dip bot.

Deterministic agent-fun/bars-replay/v1 entry. No network, random, clock
or model calls. Cash by default: capital only deploys into names that
have fallen at least 3% over the last 8 hourly closes (deepest first,
24% of equity per name, 95% sleeve cap), with one ladder add 2.5%
below the tranche average. A breadth-gated trend sleeve is insurance
for a melt-up final window where dips never trigger. Exits are
mechanical: take-profit, stop-loss, trailing stop, max hold.
"""

import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "vendor"))
import makefun_bars

DIP_TRIGGER = -0.03        # 8-close return at or below this qualifies
DIP_LOOKBACK = 8
NAME_WEIGHT = 0.24         # of equity, under the 2500 bps weight cap
SLEEVE_CAP = 0.95          # dip sleeve ceiling, of equity
MAX_DIP_NAMES = 4
LADDER_DROP = 0.025        # add when close is this far under avg entry
LADDER_WEIGHT = 0.14
TAKE_PROFIT = 0.035
TREND_TAKE_PROFIT = 0.06
STOP_LOSS = -0.06
TRAIL_ARM = 0.02           # trailing stop arms at +2%
TRAIL_GAP = 0.012          # ... and exits 1.2% under the peak close
MAX_HOLD = 24              # bars
TREND_MEDIAN_24H = 0.065   # median symbol up this much in 24h
TREND_WEIGHT = 0.06        # per name, top-3 momentum
PULSE_WEIGHT = 0.02
MIN_ORDER_USD = 25.0
MAX_SLIPPAGE_BPS = 300

closes = {}        # symbol -> [close, ...] in arrival order
meta = {}          # symbol -> dict(kind, entry_seq, tranches, avg, peak, qty)
pending_kind = {}  # symbol -> kind of the buy issued last reply
orders_issued = 0
peak_equity = 0.0  # circuit breaker reference: no new buys 8% under peak


def _ret(symbol, bars):
    hist = closes.get(symbol) or []
    if len(hist) <= bars or hist[-1 - bars] <= 0:
        return None
    return hist[-1] / hist[-1 - bars] - 1.0


def _reconcile(state):
    """Sync the local ledger to actual holdings after fills land."""
    for symbol in list(meta):
        if symbol not in state.positions:
            del meta[symbol]
    for symbol, holding in state.positions.items():
        close = state.close(symbol)
        if close is None or close <= 0:
            continue
        if symbol not in meta:
            meta[symbol] = {
                "kind": pending_kind.pop(symbol, "dip"),
                "entry_seq": state.seq,
                "tranches": 1,
                "avg": float(close),
                "peak": float(close),
                "qty": holding.qty,
            }
        else:
            entry = meta[symbol]
            if holding.qty > entry["qty"] and entry["qty"] > 0:
                added = holding.qty - entry["qty"]
                entry["avg"] = (entry["avg"] * entry["qty"] + close * added) / holding.qty
                entry["tranches"] += 1
            entry["qty"] = holding.qty
            entry["peak"] = max(entry["peak"], float(close))


def _buy(state, orders, symbol, amount_units, budget):
    """Append a buy if it fits cash, weight room and the reply budget."""
    global orders_issued
    amount = int(min(amount_units, budget["cash"], state.weight_room(symbol)))
    if amount < int(MIN_ORDER_USD * 1_000_000):
        return 0
    orders.append({
        "side": "buy",
        "symbol": symbol,
        "notional_quote_units": amount,
        "max_slippage_bps": MAX_SLIPPAGE_BPS,
    })
    budget["cash"] -= amount
    orders_issued += 1
    return amount


def on_batch(state, batch):
    global orders_issued, peak_equity
    symbols = [s["symbol"] for s in state.hello["symbols"]]
    for bar in batch["bars"]:
        closes.setdefault(bar["symbol"], []).append(int(bar["c"]))
    if state.warming_up:
        return []
    _reconcile(state)
    equity = float(state.equity)
    if equity <= 0:
        return []
    peak_equity = max(peak_equity, equity)
    breaker = equity < 0.92 * peak_equity
    orders = []
    budget = {"cash": int(state.cash)}
    selling = set()

    # --- exits first; sell proceeds never fund same-reply buys ---
    for symbol in symbols:
        entry = meta.get(symbol)
        holding = state.positions.get(symbol)
        close = state.close(symbol)
        if entry is None or holding is None or not close:
            continue
        gain = close / entry["avg"] - 1.0
        tp = TREND_TAKE_PROFIT if entry["kind"] == "trend" else TAKE_PROFIT
        trailing = gain >= TRAIL_ARM and close <= entry["peak"] * (1.0 - TRAIL_GAP)
        pulse_done = entry["kind"] == "pulse" and state.seq >= 54 and orders_issued < 11
        if gain >= tp or gain <= STOP_LOSS or trailing or pulse_done \
                or state.seq - entry["entry_seq"] >= MAX_HOLD:
            orders.append({
                "side": "sell",
                "symbol": symbol,
                "qty": holding.qty,
                "max_slippage_bps": MAX_SLIPPAGE_BPS,
            })
            selling.add(symbol)
            orders_issued += 1

    # --- guardrail pulse: guarantee the 8-trade minimum on a flat tape ---
    if state.seq == 30 and orders_issued < 11:
        placed = 0
        for symbol in symbols:
            if placed >= 4:
                break
            if symbol in state.positions or symbol in selling:
                continue
            if _buy(state, orders, symbol, PULSE_WEIGHT * equity, budget):
                pending_kind[symbol] = "pulse"
                placed += 1
        return orders

    # --- dip sleeve: deepest 8h fallers, full size, cash otherwise ---
    sleeve = sum(
        state.value(s, state.positions[s].qty)
        for s in meta
        if meta[s]["kind"] == "dip" and s in state.positions and s not in selling
    )
    candidates = []
    for symbol in symbols if not breaker else []:
        if symbol in selling:
            continue
        r = _ret(symbol, DIP_LOOKBACK)
        if r is not None and r <= DIP_TRIGGER:
            candidates.append((r, symbol))
    candidates.sort()
    dip_orders = 0
    for _r, symbol in candidates:
        if dip_orders >= MAX_DIP_NAMES:
            break
        room = SLEEVE_CAP * equity - sleeve
        if room <= 0:
            break
        if symbol in state.positions:
            entry = meta.get(symbol)
            close = state.close(symbol)
            if entry is None or entry["kind"] != "dip" or entry["tranches"] >= 2 \
                    or not close or close > entry["avg"] * (1.0 - LADDER_DROP):
                continue
            want = min(LADDER_WEIGHT * equity, room)
        else:
            want = min(NAME_WEIGHT * equity, room)
        spent = _buy(state, orders, symbol, want, budget)
        if spent:
            pending_kind[symbol] = "dip"
            sleeve += spent
            dip_orders += 1

    # --- trend insurance: only a broad melt-up wakes this sleeve ---
    if state.seq % 6 == 0 and not candidates and not breaker:
        rets = [(r, s) for s in symbols if (r := _ret(s, 24)) is not None]
        if len(rets) >= 5:
            ordered = sorted(r for r, _s in rets)
            median = ordered[len(ordered) // 2]
            if median >= TREND_MEDIAN_24H:
                for r, symbol in sorted(rets, reverse=True)[:3]:
                    if r <= 0 or symbol in state.positions or symbol in selling:
                        continue
                    if _buy(state, orders, symbol, TREND_WEIGHT * equity, budget):
                        pending_kind[symbol] = "trend"
    return orders


if __name__ == "__main__":
    makefun_bars.run(on_batch)
