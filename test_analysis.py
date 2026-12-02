import unittest
from unittest.mock import patch, Mock

import pandas as pd

from analysis import rolling_returns, analyse_daily_returns, annualised_return, contribution_history, calculate_metrics, calculate_portfolio, load_comparison, load_prices
from currency import convert_prices
from market_data import TiingoProvider
from scenario import savings_scenario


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

    def test_three_investment_portfolio(self):
        data = pd.DataFrame({"A": [100., 110., 120.], "B": [100., 90., 80.], "C": [50., 50., 60.]},
                            index=pd.date_range("2026-01-01", periods=3))
        metrics, values, drawdowns = calculate_portfolio(data, {"A": 0.5, "B": 0.25, "C": 0.25}, 100)
        # 50 in A grows to 60, 25 in B falls to 20, 25 in C grows to 30.
        self.assertAlmostEqual(values.iloc[-1], 110)
        self.assertAlmostEqual(metrics["period_return"], 0.10)
        with self.assertRaises(ValueError):
            calculate_portfolio(data, {"A": 0.5, "B": 0.5, "C": 0.5}, 100)

    def test_dates_before_exchange_rates_are_left_out(self):
        data = pd.DataFrame({"SPY": [100., 101., 102., 103., 104.]},
                            index=pd.date_range("1998-12-30", periods=5))
        data.attrs["currencies"] = {"SPY": "USD"}
        rates = pd.Series(0.5, index=pd.date_range("1999-01-01", "1999-01-03"))
        converted = convert_prices(data, "GBP", lambda *args: rates)
        self.assertEqual(converted.index[0], pd.Timestamp("1999-01-01"))
        self.assertEqual(list(converted["SPY"]), [51., 51.5, 52.])
        self.assertEqual(converted.attrs["fx_start"], "1999-01-01")

    def test_yearly_return_worked_example(self):
        # 100 to 121 over 731 days is just under 10% a year.
        values = pd.Series([100., 110., 121.], index=pd.to_datetime(["2024-01-01", "2025-01-01", "2026-01-01"]))
        self.assertAlmostEqual(annualised_return(values), 0.10, places=3)

    def test_rolling_return_compares_with_a_year_earlier(self):
        dates = pd.to_datetime(["2024-01-02", "2024-07-01", "2025-01-02", "2025-07-01"])
        result = rolling_returns(pd.DataFrame({"A": [100., 120., 110., 180.]}, index=dates))
        self.assertEqual(list(result.index), list(dates[2:]))
        self.assertAlmostEqual(result["A"].iloc[0], 0.10)
        self.assertAlmostEqual(result["A"].iloc[1], 0.50)

    def test_monthly_deposit_worked_example(self):
        data = pd.DataFrame({"A": [100., 200., 200.]}, index=pd.to_datetime(["2026-01-05", "2026-02-02", "2026-02-03"]))
        values, invested, _ = contribution_history(data, 100, 100)
        # 100 buys 1 unit at 100, then 100 buys half a unit at 200: 1.5 units at 200.
        self.assertAlmostEqual(values["A"].iloc[-1], 300)
        self.assertEqual(invested.iloc[-1], 200)

    def test_opposite_moves_have_negative_correlation(self):
        data = pd.DataFrame({"A": [100., 110., 99.], "B": [100., 90., 99.]}, index=pd.date_range("2026-01-01", periods=3))
        self.assertAlmostEqual(analyse_daily_returns(data)[2].loc["A", "B"], -1)

    def test_savings_scenario_known_cases(self):
        self.assertAlmostEqual(savings_scenario(1000, 0, 10, 0.05)["Balance"].iloc[-1], 1628.89, places=2)
        self.assertAlmostEqual(savings_scenario(1000, 100, 10, 0)["Balance"].iloc[-1], 13000)
        # 1% a month compounds to 12.6825% a year. Standard annuity results for 100 a month over a year.
        yearly = 1.01 ** 12 - 1
        self.assertAlmostEqual(savings_scenario(0, 100, 1, yearly)["Balance"].iloc[-1], 1268.25, places=2)
        self.assertAlmostEqual(savings_scenario(0, 100, 1, yearly, True)["Balance"].iloc[-1], 1280.93, places=2)
        for values in ((0, 0, 1, 0.05), (-1, 10, 1, 0.05), (100, 0, 0, 0.05), (100, 0, 1, -1)):
            with self.subTest(values=values), self.assertRaises(ValueError):
                savings_scenario(*values)

    @patch("analysis.load_prices")
    def test_comparison_uses_shared_dates(self, load):
        dates = pd.date_range("2026-01-01", periods=5)
        load.side_effect = [pd.Series([1., 2., 3., 4.], index=dates[:4]),
                            pd.Series([2., 3., 4., 5.], index=dates[1:])]
        data = load_comparison(["SPY", "GLD"], "1y", provider=Mock(source="Tiingo adjusted closes"))
        self.assertEqual(list(data.index), list(dates[1:4]))
        self.assertEqual(list(data.columns), ["SPY", "GLD"])

    @patch("analysis.load_prices")
    def test_insufficient_shared_history(self, load):
        dates = pd.date_range("2026-01-01", periods=4)
        load.side_effect = [pd.Series([1., 2., 3.], index=dates[:3]),
                            pd.Series([1., 2., 3.], index=dates[1:])]
        with self.assertRaises(ValueError):
            load_comparison(["SPY", "GLD"], "1y", provider=Mock(source="Tiingo adjusted closes"))

    @patch("market_data.requests.get")
    def test_download_options_and_cleaning(self, get):
        metadata = Mock(status_code=200)
        metadata.json.return_value = {"exchangeCode": "NYSE ARCA"}
        history = Mock(status_code=200)
        history.json.return_value = [
            {"date": "2025-01-03T00:00:00Z", "adjClose": 120.},
            {"date": "2025-01-01T00:00:00Z", "adjClose": 100.},
            {"date": "2025-01-02T00:00:00Z", "adjClose": 110.},
        ]
        get.side_effect = [metadata, history]
        prices = load_prices("SPY", "6mo", provider=TiingoProvider("sample-only"))
        self.assertEqual(list(prices), [100., 110., 120.])
        self.assertEqual(prices.attrs["currency"], "USD")
        self.assertEqual(get.call_args.kwargs["params"]["resampleFreq"], "daily")

    @patch("market_data.requests.get")
    def test_exchange_is_looked_up_once_per_ticker(self, get):
        metadata = Mock(status_code=200)
        metadata.json.return_value = {"exchangeCode": "NYSE ARCA"}
        history = Mock(status_code=200)
        history.json.return_value = [
            {"date": f"2025-01-0{day}T00:00:00Z", "adjClose": 100. + day} for day in (1, 2, 3)]
        get.side_effect = [metadata, history, history]
        provider = TiingoProvider("sample-only")
        load_prices("SPY", "1y", provider=provider)
        load_prices("SPY", "5y", provider=provider)
        self.assertEqual(get.call_count, 3)

    @patch("market_data.requests.get")
    def test_empty_download(self, get):
        metadata = Mock(status_code=200)
        metadata.json.return_value = {"exchangeCode": "NYSE ARCA"}
        history = Mock(status_code=200)
        history.json.return_value = []
        get.side_effect = [metadata, history]
        with self.assertRaises(ValueError):
            load_prices("SPY", provider=TiingoProvider("sample-only"))


if __name__ == "__main__":
    unittest.main()
