import unittest
from unittest.mock import Mock, patch

import pandas as pd
import streamlit as st
from streamlit.testing.v1 import AppTest

from currency import DEFAULT_CURRENCIES
from market_data import MarketDataUnavailable
from web_ui import benchmark_text, headline_text

SPY, GOLD, QQQ = "SPY · SPDR S&P 500 ETF", "GLD · SPDR Gold Shares", "QQQ · Invesco QQQ"
VTI, BOND, APPLE = "VTI · Vanguard Total Stock Market ETF", "BND · Vanguard Total Bond Market ETF", "AAPL · Apple"


class BrowserTests(unittest.TestCase):
    def setUp(self):
        # Replace every network call with sample data, so the tests never need a key or internet.
        patches = [
            patch("market_data.get_data_provider", return_value=Mock(source="Sample prices")),
            patch("analysis.load_comparison", side_effect=self.prices),
            patch("currency.available_currencies", return_value=DEFAULT_CURRENCIES),
            patch("currency.exchange_rates", side_effect=self.rates),
        ]
        self.mocks = [item.start() for item in patches]
        for item in patches:
            self.addCleanup(item.stop)
        self.mock_load = self.mocks[1]
        st.cache_data.clear()
        self.addCleanup(st.cache_data.clear)
        self.app = AppTest.from_file("app.py", default_timeout=30)

    @staticmethod
    def prices(symbols, period, start=None, end=None, provider=None):
        data = pd.DataFrame({symbol: [100., 110., 105.] for symbol in symbols},
                            index=pd.date_range("2026-01-01", periods=3))
        data.attrs.update(currencies={symbol: "USD" for symbol in symbols}, source="Sample prices")
        return data

    @staticmethod
    def rates(base, quote, start, end):
        return pd.Series(0.8, index=pd.date_range(start, end))

    def test_controls_and_cache(self):
        app = self.app.run()
        self.assertFalse(app.exception)
        self.assertEqual(self.mock_load.call_count, 1)
        app.number_input(key="starting_amount").set_value(1000.).run()
        app.toggle(key="dark_mode").set_value(True).run()
        self.assertEqual(self.mock_load.call_count, 1)
        app.radio(key="period").set_value("5y").run()
        app.multiselect(key="investments").set_value([APPLE, GOLD]).run()
        self.assertFalse(app.exception)
        self.assertIn("AAPL", app.subheader[0].value)
        self.assertEqual(app.metric[0].value, "£1,050.00")

    def test_one_investment_is_not_enough(self):
        app = self.app.run()
        app.multiselect(key="investments").set_value([SPY]).run()
        self.assertFalse(app.exception)
        self.assertEqual(app.info[0].value, "Choose 2 to 5 investments to compare.")

    def test_three_and_five_investments(self):
        app = self.app.run()
        app.multiselect(key="investments").set_value([SPY, GOLD, QQQ]).run()
        self.assertFalse(app.exception)
        self.assertEqual(app.subheader[0].value, "SPY, GLD and QQQ")
        app.multiselect(key="investments").set_value([SPY, GOLD, QQQ, VTI, BOND]).run()
        self.assertFalse(app.exception)
        self.assertEqual([metric.label for metric in app.metric[:5]], ["SPY", "GLD", "QQQ", "VTI", "BND"])

    def test_portfolio_weights_must_add_up(self):
        app = self.app.run()
        app.multiselect(key="investments").set_value([SPY, GOLD, QQQ]).run()
        app.checkbox(key="include_portfolio").check().run()
        self.assertEqual([app.number_input(key=f"weight_{symbol}").value for symbol in ("SPY", "GLD", "QQQ")],
                         [34, 33, 33])
        self.assertEqual(app.metric[3].label, "Portfolio")
        app.number_input(key="weight_SPY").set_value(50).run()
        self.assertFalse(app.exception)
        self.assertEqual(app.info[0].value, "Portfolio weights must add up to 100%. They add up to 116%.")

    def test_failed_download_retains_previous_comparison(self):
        app = self.app.run()
        self.mock_load.side_effect = ValueError("Example download failure")
        app.multiselect(key="investments").set_value([APPLE, GOLD]).run()
        self.assertFalse(app.exception)
        self.assertIn("SPY and GLD", app.warning[0].value)
        self.assertEqual(app.subheader[0].value, "SPY and GLD")

    def test_initial_download_failure(self):
        self.mock_load.side_effect = ValueError("Example download failure")
        app = self.app.run()
        self.assertFalse(app.exception)
        self.assertEqual(app.warning[0].value, "Example download failure")
        self.assertNotIn("last_comparison", app.session_state)

    def test_small_amount(self):
        app = self.app.run()
        app.number_input(key="starting_amount").set_value(0.01).run()
        self.assertFalse(app.exception)
        self.assertFalse(app.error)

    def test_returning_to_cached_period(self):
        app = self.app.run()
        app.radio(key="period").set_value("5y").run()
        calls = self.mock_load.call_count
        app.radio(key="period").set_value("1y").run()
        self.assertFalse(app.exception)
        self.assertEqual(self.mock_load.call_count, calls)

    def test_empty_data_has_no_chart(self):
        self.mock_load.side_effect = lambda *args, **kwargs: pd.DataFrame()
        app = self.app.run()
        self.assertFalse(app.exception)
        self.assertEqual(len(app.warning), 1)
        self.assertFalse(app.get("plotly_chart"))
        self.assertNotIn("last_comparison", app.session_state)

    def test_portfolio_is_compared_with_benchmark(self):
        app = self.app.run()
        self.assertFalse(any(box.label == "Compare with" for box in app.selectbox))
        app.checkbox(key="include_portfolio").check().run()
        self.assertEqual(app.selectbox(key="benchmark").value, "SPY")
        self.assertTrue(any("than SPY" in item.value or "as SPY" in item.value for item in app.markdown))
        app.selectbox(key="benchmark").set_value("GLD").run()
        self.assertFalse(app.exception)
        self.assertTrue(any("as GLD" in item.value or "than GLD" in item.value for item in app.markdown))

    def test_benchmark_text(self):
        portfolio = {"period_return": 0.05, "annualised_volatility": 0.10, "max_drawdown": -0.08}
        benchmark = {"period_return": 0.08, "annualised_volatility": 0.15, "max_drawdown": -0.12}
        self.assertEqual(benchmark_text(portfolio, benchmark, "SPY"),
                         "The portfolio returned 3.00 percentage points less than SPY, "
                         "with lower volatility and a smaller biggest fall.")
        self.assertEqual(benchmark_text(benchmark, portfolio, "GLD"),
                         "The portfolio returned 3.00 percentage points more than GLD, "
                         "with higher volatility and a larger biggest fall.")

    def test_link_sets_starting_choices(self):
        self.app.query_params.update(tickers="qqq,VTI,BND", period="5y", currency="usd", amount="250")
        app = self.app.run()
        self.assertFalse(app.exception)
        self.assertEqual(app.subheader[0].value, "QQQ, VTI and BND")
        self.assertEqual(app.radio(key="period").value, "5y")
        self.assertEqual(app.number_input(key="starting_amount").value, 250)
        self.assertEqual(app.selectbox(key="display_currency").value, "USD")

    def test_bad_link_uses_defaults(self):
        self.app.query_params.update(tickers="SPY", period="10y", currency="XYZ", amount="nan")
        app = self.app.run()
        self.assertFalse(app.exception)
        self.assertEqual(app.subheader[0].value, "SPY and GLD")
        self.assertEqual(app.radio(key="period").value, "1y")
        self.assertEqual(app.selectbox(key="display_currency").value, "GBP")
        self.assertEqual(app.number_input(key="starting_amount").value, 100)

    def test_link_follows_choices(self):
        app = self.app.run()
        self.assertEqual(app.query_params["tickers"], "SPY,GLD")
        app.radio(key="period").set_value("max").run()
        self.assertFalse(app.exception)
        self.assertEqual(app.query_params["period"], "max")
        self.assertEqual(self.mock_load.call_args.args[1], "max")

    def test_cards_show_annualised_return(self):
        def two_years(symbols, period, start=None, end=None, provider=None):
            data = self.prices(symbols, period)
            data.index = pd.to_datetime(["2024-01-02", "2025-01-02", "2026-01-02"])
            return data
        self.mock_load.side_effect = two_years
        app = self.app.run()
        self.assertFalse(app.exception)
        # 100 to 105 over two years is about 2.47% a year.
        self.assertTrue(any(item.value == "+2.47% a year" for item in app.caption))

    def test_missing_key_shows_message(self):
        self.mocks[0].side_effect = MarketDataUnavailable("Price data is not configured yet.")
        app = self.app.run()
        self.assertFalse(app.exception)
        self.assertEqual(app.info[0].value, "Price data is not configured yet.")
        self.mock_load.assert_not_called()

    def test_savings_calculator(self):
        self.mocks[0].side_effect = MarketDataUnavailable("No key.")
        app = self.app.run().switch_page("calculator.py").run()
        app.slider(key="calculator_rate").set_value(0.).run()
        self.assertFalse(app.exception)
        # 1,000 plus 100 a month for 10 years, with no growth.
        self.assertIn("£13,000.00", [item.value for item in app.metric])

    def test_calculator_uses_past_return(self):
        # 100 to 121 over 731 days is 9.99% a year (10% over two years of 365 days), with no currency change.
        prices = pd.Series([100., 110., 121.], index=pd.to_datetime(["2024-01-01", "2025-01-01", "2026-01-01"]))
        prices.attrs["currency"] = "USD"
        with patch("analysis.load_prices", return_value=prices) as load:
            app = self.app.run().switch_page("calculator.py").run()
            app.selectbox(key="display_currency").set_value("USD").run()
            app.segmented_control(key="calculator_source").set_value("Use a real investment").run()
            self.assertFalse(app.exception)
            self.assertEqual(load.call_args.args[0], "SPY")
        self.assertTrue(any("grew +9.99% a year in USD" in item.value for item in app.caption))

    def test_calculator_falls_back_without_prices(self):
        with patch("analysis.load_prices", side_effect=MarketDataUnavailable("No key.")):
            app = self.app.run().switch_page("calculator.py").run()
            app.segmented_control(key="calculator_source").set_value("Use a real investment").run()
        self.assertFalse(app.exception)
        self.assertEqual(app.info[0].value, "No key. Using 5% instead.")

    def test_headline_text(self):
        metrics = {"SPY": {"period_return": 0.1}, "GLD": {"period_return": -0.05}}
        self.assertEqual(headline_text(["SPY", "GLD"], metrics),
                         "SPY did best over these dates (+10.0%) and GLD did worst (-5.0%).")


if __name__ == "__main__":
    unittest.main()
