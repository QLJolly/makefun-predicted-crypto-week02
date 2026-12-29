import unittest

from strategy import (MAX_COIN_SHARE, MAX_EXPOSURE, MAX_ORDER_SHARE,
                      breadth_scale, build_plan, plan_summary, trend_multiplier)

PRICES = {"BTC-USD": 49000.0, "ETH-USD": 1570.0, "SOL-USD": 60.0,
          "XRP-USD": 1.9, "LINK-USD": 7.6, "AVAX-USD": 5.6, "ADA-USD": 0.12}
FLAT = {s: [100.0] * 40 for s in PRICES}
UP = {s: [100.0 + i for i in range(40)] for s in PRICES}
DOWN = {s: [140.0 - i for i in range(40)] for s in PRICES}


class TrendTests(unittest.TestCase):
    def test_short_history_is_neutral(self):
        self.assertEqual(trend_multiplier([1.0, 2.0]), 1.0)
        self.assertEqual(trend_multiplier([]), 1.0)

    def test_uptrend_tilts_up_downtrend_tilts_down(self):
        self.assertGreater(trend_multiplier(UP["BTC-USD"]), 1.0)
        self.assertLess(trend_multiplier(DOWN["BTC-USD"]), 1.0)

    def test_multiplier_is_clamped(self):
        moon = [1.0] * 39 + [1000.0]
        crash = [1000.0] * 39 + [1.0]
        self.assertLessEqual(trend_multiplier(moon), 1.25)
        self.assertGreaterEqual(trend_multiplier(crash), 0.35)


class PlanTests(unittest.TestCase):
    def test_flat_market_plan_shape(self):
        orders = build_plan(100_000.0, PRICES, FLAT)
        self.assertEqual(len(orders), 12)
        self.assertTrue(all(o.side == "buy" for o in orders))
        summary = plan_summary(orders, 100_000.0)
        self.assertLessEqual(summary["invested_usd"], 100_000.0 * MAX_EXPOSURE + 1)
        for symbol, amount in summary["by_symbol"].items():
            self.assertLessEqual(amount, 100_000.0 * MAX_COIN_SHARE + 1, symbol)
        for o in orders:
            self.assertLessEqual(o.notional_usd, 100_000.0 * MAX_ORDER_SHARE)

    def test_breadth_scales_exposure(self):
        up = plan_summary(build_plan(100_000.0, PRICES, UP), 100_000.0)
        down = plan_summary(build_plan(100_000.0, PRICES, DOWN), 100_000.0)
        self.assertGreater(up["invested_usd"], down["invested_usd"])
        self.assertGreater(down["invested_usd"], 0)  # never fully out

    def test_breadth_scale_bounds(self):
        self.assertAlmostEqual(breadth_scale({"A": 0.5}), 0.20)
        self.assertAlmostEqual(breadth_scale({"A": 1.2}), MAX_EXPOSURE)

    def test_missing_price_skips_coin(self):
        prices = dict(PRICES)
        del prices["ADA-USD"]
        orders = build_plan(100_000.0, prices, FLAT)
        self.assertFalse(any(o.symbol == "ADA-USD" for o in orders))
        self.assertGreaterEqual(len(orders), 10)

    def test_small_account_merges_dust_tranches(self):
        orders = build_plan(5_000.0, PRICES, FLAT)
        self.assertTrue(all(o.notional_usd >= 250.0 for o in orders))

    def test_bad_inputs_raise(self):
        with self.assertRaises(ValueError):
            build_plan(0.0, PRICES, FLAT)
        with self.assertRaises(ValueError):
            build_plan(100_000.0, {}, FLAT)


if __name__ == "__main__":
    unittest.main()
