"""Performance report: is the bot actually growing the portfolio, and does it
beat simply holding SOL or holding cash?"""

from __future__ import annotations

from datetime import datetime, timezone

from solbot.engine import ScanRow
from solbot.store import Store


def _ts(ts: float) -> str:
    return datetime.fromtimestamp(ts, timezone.utc).strftime("%Y-%m-%d %H:%M")


def max_drawdown_pct(values: list[float]) -> float:
    peak, worst = 0.0, 0.0
    for v in values:
        peak = max(peak, v)
        if peak > 0:
            worst = max(worst, (1 - v / peak) * 100)
    return worst


def summary(store: Store) -> dict:
    curve = store.equity_curve()
    closed = store.closed_positions()
    open_pos = store.open_positions()
    trades = store.trades()
    start_equity = store.get_state("start_equity")
    if start_equity is None or not curve:
        return {}

    equity = curve[-1]["equity"]
    start_sol = store.get_state("start_sol_price")
    sol_now = curve[-1]["sol_price"]
    pnls = [(p.proceeds_usd or 0) - p.cost_usd for p in closed]
    wins = [x for x in pnls if x > 0]
    losses = [x for x in pnls if x <= 0]
    # Execution cost = what we paid vs. the market mid price, plus network fees.
    exec_cost = 0.0
    for t in trades:
        if t["mid_price"] > 0 and t["fill_price"] > 0:
            if t["side"] == "buy":
                exec_cost += t["usd"] * (1 - t["mid_price"] / t["fill_price"])
            else:
                exec_cost += t["usd"] * (t["mid_price"] / t["fill_price"] - 1)
        exec_cost += t["fee_usd"]

    return {
        "since": curve[0]["ts"],
        "until": curve[-1]["ts"],
        "days": (curve[-1]["ts"] - curve[0]["ts"]) / 86400,
        "start_equity": start_equity,
        "equity": equity,
        "cash": curve[-1]["cash"],
        "return_pct": (equity / start_equity - 1) * 100,
        "sol_hold_return_pct": (sol_now / start_sol - 1) * 100 if start_sol and sol_now else None,
        "max_drawdown_pct": max_drawdown_pct([r["equity"] for r in curve]),
        "closed_trades": len(closed),
        "open_positions": len(open_pos),
        "win_rate_pct": len(wins) / len(pnls) * 100 if pnls else None,
        "avg_win": sum(wins) / len(wins) if wins else None,
        "avg_loss": sum(losses) / len(losses) if losses else None,
        "profit_factor": sum(wins) / -sum(losses) if losses and sum(losses) < 0 else None,
        "realized_pnl": sum(pnls),
        "unrealized_pnl": sum(p.value() - p.cost_usd for p in open_pos),
        "execution_cost": exec_cost,
    }


def _fmt(v, spec: str = ".2f", suffix: str = "") -> str:
    return "n/a" if v is None else f"{v:{spec}}{suffix}"


def render(store: Store) -> str:
    s = summary(store)
    if not s:
        return "No data yet. Run the bot first: python -m solbot run"

    lines = [
        f"solbot paper account  {_ts(s['since'])} -> {_ts(s['until'])} UTC ({s['days']:.1f} days)",
        "",
        f"  Equity            ${s['equity']:.2f}  (started ${s['start_equity']:.2f}, cash ${s['cash']:.2f})",
        f"  Bot return        {s['return_pct']:+.2f}%",
        f"  Hold SOL instead  {_fmt(s['sol_hold_return_pct'], '+.2f', '%')}",
        f"  Hold cash         +0.00%",
        f"  Max drawdown      {s['max_drawdown_pct']:.2f}%",
        "",
        f"  Closed trades     {s['closed_trades']}   open positions {s['open_positions']}",
        f"  Win rate          {_fmt(s['win_rate_pct'], '.1f', '%')}",
        f"  Avg win / loss    ${_fmt(s['avg_win'])} / ${_fmt(s['avg_loss'])}",
        f"  Profit factor     {_fmt(s['profit_factor'])}",
        f"  Realized P&L      ${s['realized_pnl']:+.2f}   unrealized ${s['unrealized_pnl']:+.2f}",
        f"  Execution costs   ${s['execution_cost']:.2f}  (price impact, slippage and fees)",
    ]

    open_pos = store.open_positions()
    if open_pos:
        lines += ["", "Open positions:"]
        for p in open_pos:
            pnl = p.value() - p.cost_usd
            lines.append(f"  {p.symbol:<10} {p.tier:<8} cost ${p.cost_usd:7.2f}  value ${p.value():7.2f}"
                         f"  {pnl:+7.2f} ({pnl / p.cost_usd * 100:+.1f}%)  since {_ts(p.entry_ts)}")

    closed = store.closed_positions()
    if closed:
        lines += ["", "Last closed trades:"]
        for p in closed[-10:]:
            pnl = (p.proceeds_usd or 0) - p.cost_usd
            lines.append(f"  {p.symbol:<10} {pnl:+7.2f} ({pnl / p.cost_usd * 100:+6.1f}%)  "
                         f"{_ts(p.entry_ts)} -> {_ts(p.exit_ts or 0)}  {p.exit_reason}")

        by_token: dict[str, float] = {}
        for p in closed:
            by_token[p.symbol] = by_token.get(p.symbol, 0.0) + (p.proceeds_usd or 0) - p.cost_usd
        lines += ["", "Realized P&L by token:"]
        for sym, pnl in sorted(by_token.items(), key=lambda kv: kv[1], reverse=True):
            lines.append(f"  {sym:<10} {pnl:+.2f}")

    if s["days"] < 14 or s["closed_trades"] < 30:
        lines += ["", "Note: too little history to judge the strategy yet "
                      "(aim for 2+ weeks and 30+ closed trades)."]
    return "\n".join(lines)


def render_scan(rows: list[ScanRow]) -> str:
    out = [f"{'token':<10} {'tier':<8} {'price':>12} {'liq $':>12} {'vol24 $':>12} {'1h %':>7}  status"]
    order = sorted(rows, key=lambda r: (r.signal is None, not (r.signal and r.signal.ok),
                                        -(r.signal.score if r.signal else 0)))
    for r in order:
        s = r.snap
        if r.filter_fails:
            status = "FILTERED: " + "; ".join(r.filter_fails)
        elif r.signal and r.signal.ok:
            status = f"BUY SIGNAL (score {r.signal.score:.1f}): " + ", ".join(r.signal.reasons)
        else:
            status = "watching: " + "; ".join(r.signal.reasons if r.signal else [])
        out.append(f"{s.symbol[:10]:<10} {r.tier:<8} {s.price_usd:>12.6g} {s.liquidity_usd:>12,.0f} "
                   f"{s.volume_h24:>12,.0f} {s.change_h1:>+7.1f}  {status}")
    return "\n".join(out)
