import unittest
from unittest.mock import Mock, patch

import pandas as pd
import streamlit as st
from streamlit.testing.v1 import AppTest

from currency import DEFAULT_CURRENCIES
from market_data import MarketDataUnavailable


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
        app.radio(key="appearance").set_value("dark").run()
        self.assertEqual(self.mock_load.call_count, 1)
        app.radio(key="period").set_value("5y").run()
        app.selectbox(key="first_investment").set_value("AAPL · Apple").run()
        self.assertFalse(app.exception)
        self.assertIn("AAPL", app.subheader[0].value)
        self.assertEqual(app.metric[0].value, "£1,050.00")

    def test_duplicate_selection(self):
        app = self.app.run()
        app.selectbox(key="second_investment").set_value("SPY · SPDR S&P 500 ETF").run()
        self.assertFalse(app.exception)
        self.assertEqual(app.info[0].value, "Choose two different investments.")

    def test_failed_download_retains_previous_comparison(self):
        app = self.app.run()
        self.mock_load.side_effect = ValueError("Example download failure")
        app.selectbox(key="first_investment").set_value("AAPL · Apple").run()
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

    def test_missing_key_shows_message(self):
        self.mocks[0].side_effect = MarketDataUnavailable("Price data is not configured yet.")
        app = self.app.run()
        self.assertFalse(app.exception)
        self.assertEqual(app.info[0].value, "Price data is not configured yet.")
        self.mock_load.assert_not_called()

if __name__ == "__main__":
    unittest.main()
