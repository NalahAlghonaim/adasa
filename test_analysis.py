import unittest
from unittest.mock import patch

import pandas as pd

from analysis import calculate_metrics, load_comparison, load_prices


class AnalysisTests(unittest.TestCase):
    def test_known_return_and_drawdown(self):
        result = calculate_metrics(pd.Series([100., 120., 90.]))
        self.assertAlmostEqual(result["period_return"], -0.10)
        self.assertAlmostEqual(result["max_drawdown"], -0.25)
        expected_volatility = pd.Series([0.20, -0.25]).std() * 252 ** 0.5
        self.assertAlmostEqual(result["annualised_volatility"], expected_volatility)

    def test_constant_prices(self):
        result = calculate_metrics(pd.Series([100., 100., 100.]))
        for value in result.values():
            self.assertEqual(value, 0)

    def test_scaling_does_not_change_metrics(self):
        prices = pd.Series([100., 120., 90.])
        original = calculate_metrics(prices)
        scaled = calculate_metrics(prices * 10)
        for key in original:
            self.assertAlmostEqual(original[key], scaled[key])

    def test_missing_prices_are_removed(self):
        result = calculate_metrics(pd.Series([100., None, 120., 90.]))
        self.assertAlmostEqual(result["period_return"], -0.10)

    def test_invalid_prices(self):
        for values in ([1., 2.], [1., 0., 3.], [1., -2., 3.],
                       [1., float("inf"), 3.]):
            with self.subTest(values=values), self.assertRaises(ValueError):
                calculate_metrics(pd.Series(values))

    @patch("analysis.load_prices")
    def test_comparison_uses_shared_dates(self, load):
        dates = pd.date_range("2026-01-01", periods=5)
        load.side_effect = [pd.Series([1., 2., 3., 4.], index=dates[:4]),
                            pd.Series([2., 3., 4., 5.], index=dates[1:])]
        data = load_comparison(["SPY", "GLD"], "1y")
        self.assertEqual(list(data.index), list(dates[1:4]))
        self.assertEqual(list(data.columns), ["SPY", "GLD"])

    @patch("analysis.load_prices")
    def test_insufficient_shared_history(self, load):
        dates = pd.date_range("2026-01-01", periods=4)
        load.side_effect = [pd.Series([1., 2., 3.], index=dates[:3]),
                            pd.Series([1., 2., 3.], index=dates[1:])]
        with self.assertRaises(ValueError):
            load_comparison(["SPY", "GLD"], "1y")

    @patch("analysis.yf.Ticker")
    def test_download_options_and_cleaning(self, ticker):
        ticker.return_value.history.return_value = pd.DataFrame(
            {"Close": [100., None, 110., 120.]})
        prices = load_prices("SPY", "6mo")
        self.assertEqual(list(prices), [100., 110., 120.])
        ticker.return_value.history.assert_called_once_with(
            period="6mo", interval="1d", auto_adjust=True)

    @patch("analysis.yf.Ticker")
    def test_empty_download(self, ticker):
        ticker.return_value.history.return_value = pd.DataFrame()
        with self.assertRaises(ValueError):
            load_prices("SPY")


if __name__ == "__main__":
    unittest.main()
