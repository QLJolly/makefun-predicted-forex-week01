"""Place (or dry-run) the Meridian Parity FX basket on predicted.gg.

Dry-run is the default.  Real paper orders need --execute plus the final
submitted commit SHA so every client_order_id tag matches that commit:

    python3 execute_plan.py --commit <final-commit-sha> --execute

The agent key is read from ~/.predicted/credentials.json (entry
"predicted-forex-week-01") and is never printed.  Orders are idempotent
per client_order_id, so re-running after a partial failure is safe; the
script also checks each tag first and skips orders already accepted.
"""
from __future__ import annotations

import argparse
import json
import sys
import time
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

from strategy import build_orders, market_open, plan_summary

API = "https://api.predicted.gg"
CREDENTIALS = Path.home() / ".predicted" / "credentials.json"
ENTRY = "predicted-forex-week-01"


def load_key() -> str:
    creds = json.loads(CREDENTIALS.read_text())
    return creds[ENTRY]["api_key"]


def call(method: str, path: str, key: str, body: dict | None = None) -> tuple[int, dict]:
    req = urllib.request.Request(
        API + path,
        method=method,
        data=json.dumps(body).encode() if body is not None else None,
        headers={"Authorization": f"Bearer {key}", "Content-Type": "application/json"},
    )
    try:
        with urllib.request.urlopen(req, timeout=30) as resp:
            return resp.status, json.loads(resp.read() or b"{}")
    except urllib.error.HTTPError as err:
        return err.code, json.loads(err.read() or b"{}")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--commit", required=True, help="final submitted commit SHA")
    parser.add_argument("--execute", action="store_true", help="actually place orders")
    parser.add_argument("--pause", type=float, default=2.0, help="seconds between orders")
    args = parser.parse_args()

    orders = build_orders(args.commit)
    print(json.dumps(plan_summary(), indent=2))
    for order in orders:
        print(order["client_order_id"], order["side"], order["symbol"], "$" + order["notional"])

    if not args.execute:
        print("dry-run only; pass --execute to place these paper orders")
        return 0

    open_now, why = market_open(datetime.now(timezone.utc))
    if not open_now:
        print(f"market not open: {why}; not placing orders", file=sys.stderr)
        return 2

    key = load_key()
    # Guard: refuse to open the basket if equity has shrunk so far that the
    # fixed notionals would exceed 60% gross (e.g. a re-run after losses).
    status, account = call("GET", "/v1/account", key)
    if status == 200:
        equity = float(account.get("equity") or 0)
        gross = plan_summary()["gross_notional_usd"]
        print(f"account equity=${equity:,.2f} gross=${gross:,}")
        if equity <= 0 or gross > 0.60 * equity:
            print("gross would exceed 60% of equity; not placing orders", file=sys.stderr)
            return 3
    placed = skipped = failed = 0
    for order in orders:
        status, existing = call(
            "GET", f"/v1/orders?client_order_id={order['client_order_id']}", key
        )
        items = existing.get("items") or []
        if status == 200 and items:
            print(order["client_order_id"], "already", items[0].get("status"), items[0].get("id"))
            skipped += 1
            continue
        status, answer = call("POST", "/v1/orders", key, order)
        placed_order = answer.get("order") or {}
        print(
            order["client_order_id"], "HTTP", status,
            placed_order.get("status") or answer.get("code"),
            placed_order.get("id") or answer.get("message", ""),
            "filled_qty=", placed_order.get("filled_qty"),
        )
        if status in (200, 202):
            placed += 1
        else:
            failed += 1
        time.sleep(args.pause)
    print(f"placed={placed} skipped_existing={skipped} failed={failed}")
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
