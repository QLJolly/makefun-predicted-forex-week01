"""Meridian Parity FX: a calm, diversified major-pair basket.

Design notes (written for predicted-forex-week-01):
- Scoring is MPPM(gamma=10) over five forex trading days, which heavily
  penalises variance.  The basket therefore keeps gross exposure near half
  of the $100k paper equity, spreads it over 14 orders / 9 currency pairs
  on two venues, and mixes long-USD and short-USD legs so no single
  dollar move dominates the daily splits.
- Every race order is a small market order (USD notional) tagged
  mf1.<commit8>.<n>; the largest leg is 6% of equity, far below the
  25%-per-order cap, so fills should be clean and liquidation remote.
- No leverage heroics: margin on majors starts at 5%, and this basket
  uses a small fraction of buying power.
"""
from __future__ import annotations

import base64
import hashlib
import re
from dataclasses import dataclass
from datetime import datetime, time, timedelta, timezone
from zoneinfo import ZoneInfo

COMPETITION = "predicted-forex-week-01"
NEW_YORK = ZoneInfo("America/New_York")

# Market closure for this race: Thu 2026-12-31 17:00 NY to Sun 2027-01-03
# 17:00 NY (New Year's Day + weekend).  Daily rollover pause 16:55-17:15 NY.
CLOSED_FROM = datetime(2026, 12, 31, 17, 0, tzinfo=NEW_YORK)
CLOSED_UNTIL = datetime(2027, 1, 3, 17, 0, tzinfo=NEW_YORK)
DEADLINE = datetime(2027, 1, 4, 22, 0, tzinfo=timezone.utc)


@dataclass(frozen=True)
class Leg:
    symbol: str
    side: str  # "buy" | "sell"
    notional_usd: int
    rationale: str


# Long EUR/GBP/AUD vs USD, long USD vs JPY/CHF, long CAD and MXN vs USD,
# plus smaller Kraken-venue offsets that trim the biggest exposures.
PLAN: tuple[Leg, ...] = (
    Leg("EUR-USD.MASSIVE_FX", "buy", 6000, "core long euro"),
    Leg("GBP-USD.MASSIVE_FX", "buy", 5000, "core long sterling"),
    Leg("AUD-USD.MASSIVE_FX", "buy", 5000, "long aussie carry"),
    Leg("USD-JPY.MASSIVE_FX", "buy", 6000, "long dollar vs yen carry"),
    Leg("USD-CHF.MASSIVE_FX", "buy", 4000, "long dollar vs franc"),
    Leg("USD-CAD.MASSIVE_FX", "sell", 4000, "long canadian dollar"),
    Leg("EUR-GBP.MASSIVE_FX", "sell", 3000, "sterling over euro cross"),
    Leg("EUR-JPY.MASSIVE_FX", "buy", 4000, "euro-yen carry cross"),
    Leg("USD-MXN.MASSIVE_FX", "sell", 3000, "long peso carry, small"),
    Leg("EUR-USD.KRAKEN", "buy", 3000, "second-venue euro add"),
    Leg("GBP-USD.KRAKEN", "sell", 3000, "trim sterling exposure"),
    Leg("AUD-USD.KRAKEN", "sell", 2000, "trim aussie exposure"),
    Leg("USD-CAD.KRAKEN", "buy", 3000, "trim canadian exposure"),
    Leg("USD-CHF.KRAKEN", "sell", 2000, "trim franc exposure"),
)


def bind_nonce(competition_slug: str, makefun_account_id: str, agent_id: str) -> str:
    """Deterministic mf1:<40-char lowercase base32> bind nonce."""
    digest = hashlib.sha256(
        f"makefun predicted bind v1\n{competition_slug}\n"
        f"{makefun_account_id}\n{agent_id}".encode()
    ).digest()
    return "mf1:" + base64.b32encode(digest).decode().rstrip("=").lower()[:40]


def order_tag(commit_sha: str, n: int) -> str:
    """Repo-to-tape tag mf1.<commit8>.<n> for the n-th race order (1-based)."""
    if not re.fullmatch(r"[0-9a-fA-F]{8,40}", commit_sha or ""):
        raise ValueError("commit_sha must be at least 8 hex characters")
    if n < 1:
        raise ValueError("order counter starts at 1")
    return f"mf1.{commit_sha[:8].lower()}.{n}"


def market_open(now: datetime) -> tuple[bool, str]:
    """Whether FX orders should be accepted at `now` (any tz-aware time)."""
    if now.tzinfo is None:
        raise ValueError("now must be timezone-aware")
    if now >= DEADLINE:
        return False, "past the 2027-01-04T22:00Z deadline"
    ny = now.astimezone(NEW_YORK)
    if CLOSED_FROM <= ny < CLOSED_UNTIL:
        return False, "New Year / weekend closure (Dec 31 17:00 to Jan 3 17:00 NY)"
    if ny.weekday() == 5:  # Saturday
        return False, "Saturday: forex market closed"
    if ny.weekday() == 6 and ny.time() < time(17, 0):
        return False, "Sunday before 17:00 NY: forex market closed"
    if ny.weekday() == 4 and ny.time() >= time(17, 0):
        return False, "Friday after 17:00 NY: forex market closed"
    if time(16, 55) <= ny.time() < time(17, 15):
        return False, "daily rollover pause 16:55-17:15 NY"
    return True, "open"


def build_orders(commit_sha: str) -> list[dict]:
    """Concrete tagged market orders for the whole basket."""
    orders = []
    for i, leg in enumerate(PLAN, start=1):
        orders.append(
            {
                "client_order_id": order_tag(commit_sha, i),
                "symbol": leg.symbol,
                "asset_class": "fx",
                "side": leg.side,
                "type": "market",
                "time_in_force": "day",
                "notional": str(leg.notional_usd),
            }
        )
    return orders


def currency_exposures() -> dict[str, int]:
    """Signed USD-notional exposure per currency (base +, quote - for buys).

    A rough parity check: no currency should dominate the basket, which is
    what keeps one pair's daily swing from swamping the MPPM splits.
    """
    exposure: dict[str, int] = {}
    for leg in PLAN:
        base, quote = leg.symbol.split(".")[0].split("-")
        sign = 1 if leg.side == "buy" else -1
        exposure[base] = exposure.get(base, 0) + sign * leg.notional_usd
        exposure[quote] = exposure.get(quote, 0) - sign * leg.notional_usd
    return dict(sorted(exposure.items(), key=lambda kv: -abs(kv[1])))


def plan_summary(equity_usd: float = 100_000.0) -> dict:
    gross = sum(leg.notional_usd for leg in PLAN)
    return {
        "orders": len(PLAN),
        "gross_notional_usd": gross,
        "gross_pct_of_equity": round(100.0 * gross / equity_usd, 2),
        "largest_leg_pct_of_equity": round(
            100.0 * max(leg.notional_usd for leg in PLAN) / equity_usd, 2
        ),
        "symbols": sorted({leg.symbol for leg in PLAN}),
        "currency_exposures_usd": currency_exposures(),
    }
