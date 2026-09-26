from __future__ import annotations

import argparse
import logging
import os
import sys
from logging.handlers import RotatingFileHandler
from pathlib import Path

from solbot.config import Config, load_config
from solbot.engine import Engine
from solbot.report import render, render_scan
from solbot.store import Store


def setup_logging(cfg: Config | None, verbose: bool, to_file: bool = True) -> None:
    handlers: list[logging.Handler] = [logging.StreamHandler(sys.stdout)]
    if cfg is not None and to_file:
        Path(cfg.log_path).parent.mkdir(parents=True, exist_ok=True)
        handlers.append(RotatingFileHandler(cfg.log_path, maxBytes=5_000_000, backupCount=5))
    logging.basicConfig(level=logging.DEBUG if verbose else logging.INFO, handlers=handlers,
                        format="%(asctime)s %(levelname)-7s %(name)s: %(message)s", force=True)


def _default_config_path() -> str | None:
    return "config.toml" if os.path.exists("config.toml") else None


def _live_engine(cfg: Config, store: Store) -> Engine:
    from solbot.sources.live import build_live_sources

    market, quoter, safety = build_live_sources(cfg)
    return Engine(cfg, store, market, quoter, safety)


def cmd_run(args, cfg: Config) -> int:
    store = Store(cfg.db_path)
    engine = _live_engine(cfg, store)
    if args.once:
        engine.step()
        print(render(store))
    else:
        try:
            engine.run_forever()
        except KeyboardInterrupt:
            logging.info("stopped")
            print(render(store))
    return 0


def cmd_scan(args, cfg: Config) -> int:
    store = Store(cfg.db_path)
    print(render_scan(_live_engine(cfg, store).scan()))
    return 0


def cmd_report(args, cfg: Config) -> int:
    print(render(Store(cfg.db_path)))
    return 0


def cmd_reset(args, cfg: Config) -> int:
    path = Path(cfg.db_path)
    if not path.exists():
        print(f"nothing to reset ({path} does not exist)")
        return 0
    if not args.yes:
        print(f"This deletes the paper account and all history in {path}. Re-run with --yes to confirm.")
        return 1
    path.unlink()
    print(f"deleted {path}")
    return 0


def cmd_simulate(args, cfg: Config) -> int:
    from solbot.sim import SimMarket

    market = SimMarket(seed=args.seed, step_seconds=cfg.poll_seconds)
    cfg.core_tokens = market.core_tokens
    store = Store(args.db)
    engine = Engine(cfg, store, market, market, market, clock=lambda: market.now)
    steps = int(args.days * 86400 / cfg.poll_seconds)
    for _ in range(steps):
        market.advance()
        engine.step()
    print(render(store))
    print("\n(Simulated market with random prices: this tests the plumbing, not profitability.)")
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="solbot", description="Autonomous Solana token trading bot (paper mode)")
    parser.add_argument("-c", "--config", default=_default_config_path(), help="TOML config (default: ./config.toml if present)")
    parser.add_argument("-v", "--verbose", action="store_true")
    sub = parser.add_subparsers(dest="command", required=True)

    p = sub.add_parser("run", help="run the trading loop")
    p.add_argument("--once", action="store_true", help="run a single cycle and exit")
    p.set_defaults(func=cmd_run)

    sub.add_parser("scan", help="screen the universe once and print signals").set_defaults(func=cmd_scan)
    sub.add_parser("report", help="print portfolio performance").set_defaults(func=cmd_report)

    p = sub.add_parser("reset", help="delete the paper account")
    p.add_argument("--yes", action="store_true")
    p.set_defaults(func=cmd_reset)

    p = sub.add_parser("simulate", help="run the bot offline against a synthetic market")
    p.add_argument("--days", type=float, default=7)
    p.add_argument("--seed", type=int, default=7)
    p.add_argument("--db", default=":memory:", help="SQLite path for the simulated ledger")
    p.set_defaults(func=cmd_simulate)

    args = parser.parse_args(argv)
    try:
        cfg = load_config(args.config)
    except (OSError, ValueError) as exc:
        parser.error(str(exc))
    setup_logging(cfg, args.verbose, to_file=args.command == "run")
    if args.command == "simulate" and not args.verbose:
        logging.getLogger("solbot").setLevel(logging.WARNING)
    return args.func(args, cfg)
