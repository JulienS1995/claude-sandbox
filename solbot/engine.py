"""The autonomous loop: discover -> price -> manage exits -> open entries -> record equity."""

from __future__ import annotations

import logging
import time
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Callable

from solbot import SOL_MINT
from solbot.broker import PaperBroker
from solbot.config import Config
from solbot.models import TokenSnapshot
from solbot.risk import entry_block_reason, position_size
from solbot.sources import MarketData, Quoter, SafetyChecker
from solbot.store import Position, Store
from solbot.strategy import Signal, entry_signal, exit_reason
from solbot.universe import Universe

log = logging.getLogger(__name__)

STALE_EXIT_CYCLES = 10  # exit a held token after this many cycles without market data
TICK_RETENTION_HOURS = 72


@dataclass
class ScanRow:
    snap: TokenSnapshot
    tier: str
    filter_fails: list[str]
    signal: Signal | None


class Engine:
    def __init__(self, cfg: Config, store: Store, market: MarketData, quoter: Quoter,
                 safety: SafetyChecker, clock: Callable[[], float] = time.time):
        self.cfg = cfg
        self.store = store
        self.market = market
        self.quoter = quoter
        self.clock = clock
        self.universe = Universe(cfg, store, market, safety)
        self.broker = PaperBroker(quoter, cfg.paper, cfg.strategy.max_price_impact_pct)
        self._missing: dict[int, int] = {}

    # --- state helpers ---------------------------------------------------
    @property
    def cash(self) -> float:
        return float(self.store.get_state("cash"))

    def _init_state(self, now: float) -> None:
        if self.store.get_state("cash") is None:
            start = self.cfg.paper.starting_cash_usd
            self.store.set_state("cash", start)
            self.store.set_state("start_equity", start)
            self.store.set_state("start_ts", now)
            self.store.set_state("peak_equity", start)
            log.info("new paper account with $%.2f", start)

    def _decimals(self, mint: str) -> int | None:
        dec = self.store.token_decimals(mint)
        if dec is None:
            dec = self.quoter.decimals([mint]).get(mint)
            if dec is not None:
                self.store.upsert_token(mint, decimals=dec)
        return dec

    def _snapshots(self, now: float, held: list[Position]) -> dict[str, TokenSnapshot]:
        mints = [SOL_MINT, *self.universe.core_mints(), *self.universe.trending_mints(now),
                 *(p.mint for p in held)]
        snaps = self.market.snapshots(dict.fromkeys(mints))
        for snap in snaps.values():
            self.universe.check_symbol(snap)
        return snaps

    # --- main cycle ------------------------------------------------------
    def step(self) -> None:
        now = self.clock()
        self._init_state(now)

        last_disc = self.store.get_state("last_discovery_ts", 0.0)
        if now - last_disc >= self.cfg.discovery.interval_minutes * 60:
            self.universe.refresh(now)
            self.store.set_state("last_discovery_ts", now)

        held = self.store.open_positions()
        snaps = self._snapshots(now, held)
        if not snaps:
            log.warning("no market data this cycle; skipping")
            return
        self.store.record_ticks(now, [(s.mint, s.price_usd, s.liquidity_usd, s.volume_h1)
                                      for s in snaps.values()])
        sol_price = snaps[SOL_MINT].price_usd if SOL_MINT in snaps else self.store.get_state("sol_price", 0.0)
        self.store.set_state("sol_price", sol_price)
        if self.store.get_state("start_sol_price") is None and sol_price:
            self.store.set_state("start_sol_price", sol_price)

        self._manage_exits(now, held, snaps, sol_price)
        self._open_entries(now, snaps, sol_price)

        held = self.store.open_positions()
        pos_value = sum(p.value() for p in held)
        equity = self.cash + pos_value
        self.store.record_equity(now, self.cash, pos_value, sol_price)
        self.store.set_state("peak_equity", max(equity, self.store.get_state("peak_equity", equity)))
        log.info("equity $%.2f (cash $%.2f, %d positions $%.2f)", equity, self.cash, len(held), pos_value)

        last_prune = self.store.get_state("last_prune_ts", 0.0)
        if now - last_prune > 3600:
            self.store.prune_ticks(now - TICK_RETENTION_HOURS * 3600)
            self.store.set_state("last_prune_ts", now)

    def _manage_exits(self, now: float, held: list[Position], snaps: dict[str, TokenSnapshot],
                      sol_price: float) -> None:
        for pos in held:
            snap = snaps.get(pos.mint)
            if snap is None:
                self._missing[pos.id] = self._missing.get(pos.id, 0) + 1
                if self._missing[pos.id] >= STALE_EXIT_CYCLES:
                    self._close(pos, now, pos.last_price, sol_price, "no market data")
                continue
            self._missing.pop(pos.id, None)
            price = snap.price_usd
            pos.high_price = max(pos.high_price, price)
            pos.last_price = price
            self.store.mark_position(pos.id, price, pos.high_price)
            prices = self.store.recent_prices(pos.mint, self.cfg.strategy.slow_ema * 2)
            reason = exit_reason(pos, price, prices, now, self.universe.tier(pos.tier), self.cfg.strategy)
            if reason:
                self._close(pos, now, price, sol_price, reason)

    def _close(self, pos: Position, now: float, mid: float, sol_price: float, reason: str) -> None:
        fill = self.broker.sell(pos.mint, pos.decimals, pos.qty_raw, sol_price)
        if fill is None:
            log.warning("could not exit %s (%s); will retry next cycle", pos.symbol, reason)
            return
        proceeds = fill.usd - fill.fee_usd
        self.store.set_state("cash", self.cash + proceeds)
        self.store.close_position(pos.id, now, fill.fill_price, proceeds, reason)
        self.store.record_trade(now, pos.id, "sell", pos.mint, pos.symbol, fill.usd, fill.fee_usd,
                                pos.qty_raw, fill.fill_price, mid, fill.price_impact_pct,
                                self.broker.mode, reason)
        pnl = proceeds - pos.cost_usd
        log.info("SELL %s: %s | $%.2f -> $%.2f (%+.2f, %+.1f%%)", pos.symbol, reason, pos.cost_usd,
                 proceeds, pnl, pnl / pos.cost_usd * 100)

    def _open_entries(self, now: float, snaps: dict[str, TokenSnapshot], sol_price: float) -> None:
        held = self.store.open_positions()
        equity = self.cash + sum(p.value() for p in held)

        day = datetime.fromtimestamp(now, timezone.utc).date().isoformat()
        if self.store.get_state("day") != day:
            self.store.set_state("day", day)
            self.store.set_state("day_start_equity", equity)

        block = entry_block_reason(equity, self.store.get_state("peak_equity", equity),
                                   self.store.get_state("day_start_equity", equity), len(held),
                                   self.cfg.risk)
        if block:
            log.debug("no new entries: %s", block)
            return

        held_mints = {p.mint for p in held}
        cooldown = self.cfg.risk.reentry_cooldown_hours * 3600
        candidates: list[tuple[Signal, TokenSnapshot, str]] = []
        for row in self.scan_rows(snaps, now):
            if row.signal is None or not row.signal.ok or row.snap.mint in held_mints:
                continue
            last_exit = self.store.last_exit_ts(row.snap.mint)
            if last_exit is not None and now - last_exit < cooldown:
                continue
            candidates.append((row.signal, row.snap, row.tier))

        slots = self.cfg.risk.max_positions - len(held)
        for sig, snap, tier_name in sorted(candidates, key=lambda c: c[0].score, reverse=True):
            if slots <= 0:
                break
            size = position_size(equity, self.cash, self.universe.tier(tier_name), self.cfg.risk)
            fee = self.broker.network_fee_usd(sol_price)
            if size <= 0 or size + fee > self.cash:
                break
            decimals = self._decimals(snap.mint)
            if decimals is None:
                log.info("skip %s: unknown decimals", snap.symbol)
                continue
            fill = self.broker.buy(snap.mint, decimals, size, sol_price)
            if fill is None:
                continue
            cost = fill.usd + fill.fee_usd
            self.store.set_state("cash", self.cash - cost)
            self.store.upsert_token(snap.mint, symbol=snap.symbol)
            pos_id = self.store.open_position(snap.mint, snap.symbol, tier_name, fill.qty_raw, decimals,
                                              cost, fill.fill_price, now)
            self.store.record_trade(now, pos_id, "buy", snap.mint, snap.symbol, fill.usd, fill.fee_usd,
                                    fill.qty_raw, fill.fill_price, snap.price_usd, fill.price_impact_pct,
                                    self.broker.mode, "; ".join(sig.reasons))
            log.info("BUY %s (%s) $%.2f @ %.8g | %s", snap.symbol, tier_name, cost, fill.fill_price,
                     ", ".join(sig.reasons))
            slots -= 1

    # --- screener --------------------------------------------------------
    def scan_rows(self, snaps: dict[str, TokenSnapshot], now: float) -> list[ScanRow]:
        rows = []
        core = set(self.universe.core_mints())
        trending = set(self.universe.trending_mints(now))
        for mint, snap in snaps.items():
            if mint not in core and mint not in trending:
                continue
            tier_name = self.universe.tier_name(mint)
            fails = self.universe.filter_failures(snap, tier_name, now)
            sig = None
            if not fails:
                prices = self.store.recent_prices(mint, self.cfg.strategy.slow_ema * 2)
                sig = entry_signal(snap, prices, self.cfg.strategy)
            rows.append(ScanRow(snap, tier_name, fails, sig))
        return rows

    def scan(self) -> list[ScanRow]:
        """One-off screener pass (records nothing except discovery/safety caches)."""
        now = self.clock()
        self.universe.refresh(now)
        snaps = self._snapshots(now, self.store.open_positions())
        return self.scan_rows(snaps, now)

    def run_forever(self) -> None:
        log.info("solbot running in %s mode, polling every %.0fs", self.broker.mode, self.cfg.poll_seconds)
        while True:
            started = time.monotonic()
            try:
                self.step()
            except Exception:  # keep the bot alive; the ledger is committed per write
                log.exception("cycle failed")
            time.sleep(max(1.0, self.cfg.poll_seconds - (time.monotonic() - started)))
