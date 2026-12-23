"""Strategy, risk rules and accounting. Used unchanged by backtest.py and bot.py.

Prices are in one quote currency. `daily` is {coin: [(day, close, volume, high, low), ...]}
oldest first, holding only COMPLETED UTC days.
"""
import signals

DEFAULTS = {
    "start_cash": 100.0,
    "rule": "votes",          # "breakout" (used live) or "votes" (the first version)
    "entry_days": [20, 30, 40, 55], "exit_days": 10,   # breakout rule: four separate entries, one exit
    "fee": 0.0020,            # exchange fee per trade
    "slippage": 0.0010,       # assumed worse fill than the quoted price
    "swing_days": 5,          # a swing high/low must stand out for this many days each side
    "cluster_days": 120,      # window for the volume profile
    "adx_level": 20,          # trend strength needed to count as a trend
    "votes_needed": 2,        # out of 3: price levels, volume cluster, trend
    "band": 0.15,             # ignore rebalances smaller than this share of equity
    "max_drawdown": 0.35,     # account circuit breaker (0 = off)
    "cooldown_days": 30,      # pause after the breaker; 0 = stay halted until resumed by hand
    "min_trade": 5.0,         # skip orders smaller than this
}
DAY = 86400
HISTORY = 290                 # daily candles the signals see, same in backtest and live


def signal(daily, cfg):
    """Target weights {coin: 0..1}, split evenly over the coins that qualify. Never above 1: no leverage."""
    if any(len(r) < cfg["cluster_days"] + 5 for r in daily.values()):
        return {c: 0.0 for c in daily}
    if cfg["rule"] == "breakout":          # each coin's weight is the share of its breakouts that are on
        w = {c: sum(x) / len(x) for c, x in ((c, signals.breakouts(r[-HISTORY:], cfg)) for c, r in daily.items())}; s = max(1.0, sum(w.values()))
        return {c: v / s for c, v in w.items()}
    on = [c for c, r in daily.items() if sum(signals.votes(r[-HISTORY:], cfg)) >= cfg["votes_needed"]]
    return {c: 1 / len(on) if c in on else 0.0 for c in daily}


def new_state(cfg, coins=("BTC", "SOL")):
    return {"cash": cfg["start_cash"], "qty": {c: 0.0 for c in coins}, "cost": {c: 0.0 for c in coins},
            "peak": cfg["start_cash"],
            "halted_until": 0, "kill": False, "last_day": 0, "fees": 0.0, "realized": 0.0}


def equity(s, px):
    return s["cash"] + sum(s["qty"][c] * px[c] for c in s["qty"])


def trade(s, cfg, ts, c, dollars, px, why, log):
    """Buy (+) or sell (-) `dollars` of coin c at px, with fee and slippage."""
    if dollars > 0:
        dollars = min(dollars, s["cash"] / (1 + cfg["fee"]))
        if dollars < cfg["min_trade"]:
            return
        fill = px * (1 + cfg["slippage"]); q = dollars / fill; fee = dollars * cfg["fee"]
        s["cash"] -= dollars + fee; s["qty"][c] += q; s["cost"][c] += dollars + fee; pnl = 0.0
    else:
        q = min(-dollars / px, s["qty"][c])
        if q <= 0:
            return
        full = q >= s["qty"][c] * 0.999
        if full:
            q = s["qty"][c]
        elif q * px < cfg["min_trade"]:
            return
        fill = px * (1 - cfg["slippage"]); gross = q * fill; fee = gross * cfg["fee"]
        basis = s["cost"][c] * q / s["qty"][c]; pnl = gross - fee - basis
        s["cash"] += gross - fee; s["qty"][c] = 0.0 if full else s["qty"][c] - q
        s["cost"][c] = 0.0 if full else s["cost"][c] - basis; s["realized"] += pnl
    s["fees"] += fee
    log.append({"ts": ts, "side": "BUY" if dollars > 0 else "SELL", "coin": c, "qty": q, "price": fill,
                "value": q * fill, "fee": fee, "pnl": pnl, "why": why, "equity": None})  # equity set by step()


def step(s, cfg, ts, px, daily, target=None):
    """One check (run hourly). Mutates state, returns the list of trades made."""
    log = []; eq = equity(s, px)
    if s["halted_until"] and s["halted_until"] > 0 and ts >= s["halted_until"]:
        s["halted_until"] = 0; s["peak"] = eq
    s["peak"] = max(s["peak"], eq)
    held = [c for c in s["qty"] if s["qty"][c] > 0]
    tripped = cfg["max_drawdown"] and eq <= s["peak"] * (1 - cfg["max_drawdown"])
    if s["kill"] or (tripped and not s["halted_until"]):
        for c in held:
            trade(s, cfg, ts, c, -s["qty"][c] * px[c], px[c], "kill switch" if s["kill"] else "drawdown stop", log)
        if not s["kill"]:
            s["halted_until"] = ts + cfg["cooldown_days"] * DAY if cfg["cooldown_days"] else -1
    if not s["kill"] and not s["halted_until"]:
        today = ts // DAY
        if today > s["last_day"]:
            fresh = target is not None or all(r and r[-1][0] == today - 1 for r in daily.values())
            if fresh:
                s["last_day"] = today
                t = dict(target) if target is not None else signal(daily, cfg)
                eq = equity(s, px); w = {c: s["qty"][c] * px[c] / eq for c in s["qty"]}
                move = {c: t[c] - w[c] for c in t
                        if abs(t[c] - w[c]) >= cfg["band"] or (t[c] == 0 and w[c] > 0)}
                for c in sorted(move, key=lambda k: move[k]):  # sells first
                    trade(s, cfg, ts, c, move[c] * eq, px[c], "chart signal", log)
    for r in log:
        r["equity"] = equity(s, px)
    return log
