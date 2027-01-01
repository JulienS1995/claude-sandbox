"""Strategy, risk rules and accounting. Used unchanged by backtest.py and bot.py.

Prices are in one quote currency. `daily` is {coin: [(day, close, volume, high, low), ...]}
oldest first, holding only COMPLETED UTC days.
"""
import signals

DEFAULTS = {
    "start_cash": 100.0,
    "rule": "votes",          # "own" (used live, see coins.py), "breakout" (until December 24, 2026) or "votes" (the first version)
    "entry_days": [20, 30, 40, 55], "exit_days": 10,   # breakout rule: four separate entries, one exit
    "fee": 0.0020,            # exchange fee per trade
    "slippage": 0.0010,       # assumed worse fill than the quoted price
    "swing_days": 5,          # a swing high/low must stand out for this many days each side
    "cluster_days": 120,      # window for the volume profile
    "adx_level": 20,          # trend strength needed to count as a trend
    "votes_needed": 2,        # out of 3: price levels, volume cluster, trend
    "max_coin": 1.0,          # most of the main money one coin may hold, measured on its current value
    "band": 0.15,             # ignore rebalances smaller than this share of equity
    "max_drawdown": 0.35,     # account circuit breaker (0 = off)
    "cooldown_days": 30,      # pause after the breaker; 0 = stay halted until resumed by hand
    "min_trade": 5.0,         # skip orders smaller than this
    "value_size": 0.0,        # share of the main money kept in BTC while it is cheap (0 = off)
    "value_below": 1.0, "value_until": 2.0,   # cheap: from price under 1x what holders paid on average (MVRV) until over 2x
    "short_size": 0.0,        # largest share of the main money in a BTC short (0 = off)
    "short_cost": 0.15,       # assumed yearly cost of holding the short
}
DAY = 86400
SHORT = "BTC short"           # held like a coin: gains 1% when BTC falls 1%, no leverage
HISTORY = 290                 # daily candles the signals see, same in backtest and live


def signal(daily, cfg, value=False):
    """Target weights {coin: 0..1}, split evenly over the coins that qualify. Never above 1: no leverage. value: BTC is cheap."""
    short = {SHORT: 0.0} if cfg["short_size"] and "BTC" in daily else {}
    if any(len(r) < cfg["cluster_days"] + 5 for r in daily.values()):
        return {**{c: 0.0 for c in daily}, **short}
    if cfg["rule"] == "breakout":          # each coin's weight is the share of its breakouts that are on
        w = {c: min(cfg["max_coin"], sum(x) / len(x)) for c, x in ((c, signals.breakouts(r[-HISTORY:], cfg)) for c, r in daily.items())}
        if value and "BTC" in w: w["BTC"] = max(w["BTC"], min(cfg["max_coin"], cfg["value_size"]))
        if short: x = signals.breakdowns(daily["BTC"][-HISTORY:], cfg); w[SHORT] = cfg["short_size"] * sum(x) / len(x)
        s = max(1.0, sum(w.values()))
        return {c: v / s for c, v in w.items()}
    on = [c for c, r in daily.items() if sum(signals.votes(r[-HISTORY:], cfg)) >= cfg["votes_needed"]]
    return {**{c: 1 / len(on) if c in on else 0.0 for c in daily}, **short}


def mark(s, cfg, ts, px):
    """Adds the short's price to px: what $1 put into it is worth now, after the holding cost. Resets to $1 while none is held."""
    if SHORT not in s["qty"]: return px
    h = s.setdefault("short", {"ref": px["BTC"], "t0": ts})
    if not s["qty"][SHORT]: h.update(ref=px["BTC"], t0=ts)
    px[SHORT] = max(1e-6, 2 - px["BTC"] / h["ref"] - cfg["short_cost"] * (ts - h["t0"]) / (365 * DAY)); return px


def new_state(cfg, coins=("BTC", "SOL")):
    if cfg["short_size"]: coins = (*coins, SHORT)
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
                "value": q * fill, "fee": fee, "pnl": pnl, "why": why, "equity": None, "coin_price": px})  # equity set by step()


def step(s, cfg, ts, px, daily, target=None):
    """One check (run hourly). Mutates state, returns the list of trades made."""
    log = []; mark(s, cfg, ts, px); eq = equity(s, px)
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
    if not s["kill"] and not s["halted_until"] and cfg["rule"] != "own":       # "own": each coin has its own model, see coins.py
        today = ts // DAY
        if today > s["last_day"]:
            fresh = target is not None or all(r and r[-1][0] == today - 1 for r in daily.values())
            if fresh:
                s["last_day"] = today
                t = dict(target) if target is not None else signal(daily, cfg, bool((s.get("value") or {}).get("on")))
                if SHORT in t and not s.get("short_ready"):          # never join a fall that was already under way when shorts were switched on
                    if t[SHORT]: t[SHORT] = 0.0
                    else: s["short_ready"] = True
                eq = equity(s, px); w = {c: s["qty"][c] * px[c] / eq for c in s["qty"]}
                move = {c: t[c] - w[c] for c in t
                        if abs(t[c] - w[c]) >= cfg["band"] or (t[c] == 0 and w[c] > 0) or (c != SHORT and w[c] > cfg["max_coin"] + 0.01)}      # grown past the limit: trim back
                for c in sorted(move, key=lambda k: move[k]):  # sells first
                    trade(s, cfg, ts, c, move[c] * eq, px[c], "BTC value buy" if c == "BTC" and move[c] > 0 and (s.get("value") or {}).get("on") else "chart signal", log)
    for r in log:
        r["equity"] = equity(s, px)
        if r["coin"] == SHORT: r["coin_price"] = px["BTC"]
    return log
