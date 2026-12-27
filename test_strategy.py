import re
import unittest
from datetime import datetime, timezone

from strategy import (
    PLAN,
    bind_nonce,
    build_orders,
    currency_exposures,
    market_open,
    order_tag,
    plan_summary,
)


class BindNonceTests(unittest.TestCase):
    def test_shape_and_determinism(self):
        nonce = bind_nonce("predicted-forex-week-01", "acct-1", "agt_x")
        self.assertEqual(len(nonce), 44)
        self.assertTrue(re.fullmatch(r"mf1:[a-z2-7]{40}", nonce))
        self.assertEqual(nonce, bind_nonce("predicted-forex-week-01", "acct-1", "agt_x"))
        self.assertNotEqual(nonce, bind_nonce("predicted-forex-week-01", "acct-1", "agt_y"))


class PlanTests(unittest.TestCase):
    def test_at_least_twelve_fx_orders_all_tagged(self):
        orders = build_orders("0123456789abcdef" * 2 + "01234567")
        self.assertGreaterEqual(len(orders), 12)
        for i, order in enumerate(orders, start=1):
            self.assertEqual(order["asset_class"], "fx")
            self.assertEqual(order["client_order_id"], f"mf1.01234567.{i}")
            self.assertIn(order["side"], ("buy", "sell"))
            self.assertGreater(int(order["notional"]), 0)

    def test_sizing_is_conservative(self):
        summary = plan_summary(100_000)
        self.assertLessEqual(summary["largest_leg_pct_of_equity"], 25)
        self.assertLess(summary["gross_pct_of_equity"], 100)
        self.assertEqual(summary["orders"], len(PLAN))

    def test_no_currency_dominates(self):
        exposures = currency_exposures()
        self.assertTrue(exposures)
        for currency, value in exposures.items():
            self.assertLessEqual(abs(value), 15_000, currency)

    def test_tag_validation(self):
        self.assertEqual(order_tag("ABCDEF12" + "0" * 32, 3), "mf1.abcdef12.3")
        with self.assertRaises(ValueError):
            order_tag("not-hex!", 1)
        with self.assertRaises(ValueError):
            order_tag("abcdef12", 0)


class MarketHoursTests(unittest.TestCase):
    def test_new_year_closure(self):
        # 2027-01-01 15:00 UTC is inside the closure.
        open_now, why = market_open(datetime(2027, 1, 1, 15, 0, tzinfo=timezone.utc))
        self.assertFalse(open_now)
        self.assertIn("closure", why)

    def test_monday_open_and_rollover(self):
        # Mon 2026-12-28 15:00 UTC = 10:00 NY: open.
        self.assertTrue(market_open(datetime(2026, 12, 28, 15, 0, tzinfo=timezone.utc))[0])
        # 22:00 UTC = 17:00 NY rollover pause.
        self.assertFalse(market_open(datetime(2026, 12, 28, 22, 0, tzinfo=timezone.utc))[0])

    def test_sunday_before_open(self):
        # Sun 2026-12-27 20:00 UTC = 15:00 NY: still closed.
        self.assertFalse(market_open(datetime(2026, 12, 27, 20, 0, tzinfo=timezone.utc))[0])
        # Sun 22:30 UTC = 17:30 NY: open.
        self.assertTrue(market_open(datetime(2026, 12, 27, 22, 30, tzinfo=timezone.utc))[0])


if __name__ == "__main__":
    unittest.main()
