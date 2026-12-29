#!/usr/bin/env python3
"""Sandbox entrypoint + local plan printer for Harbor Lantern Crypto.

In the make.fun sandbox this copies PREDICTED.json to /output/PREDICTED.json
(the only scored artifact). Locally, `python3 main.py plan [equity]` prints
the order plan the live executor would place, using public Kraken prices.
"""
from __future__ import annotations

import json
import shutil
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent


def copy_bind_receipt() -> Path:
    src = Path("/bot/PREDICTED.json")
    if not src.exists():
        src = HERE / "PREDICTED.json"
    if not src.exists():
        raise FileNotFoundError("PREDICTED.json not found next to main.py or in /bot")
    out_dir = Path("/output") if Path("/bot").exists() else HERE / "output"
    out_dir.mkdir(parents=True, exist_ok=True)
    dst = out_dir / "PREDICTED.json"
    shutil.copyfile(src, dst)
    return dst


def print_plan(equity: float) -> None:
    from strategy import build_plan, fetch_kraken, plan_summary

    prices, closes = fetch_kraken()
    orders = build_plan(equity, prices, closes)
    for i, o in enumerate(orders, 1):
        print(f"{i:2d}. buy {o.symbol:9s} ${o.notional_usd:>10,.2f} "
              f"@ ref {o.reference_price:,.4f}  qty {o.qty:.8f}")
    print(json.dumps(plan_summary(orders, equity), indent=2))


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "plan":
        print_plan(float(sys.argv[2]) if len(sys.argv) > 2 else 100_000.0)
    else:
        print(f"wrote {copy_bind_receipt()}")
