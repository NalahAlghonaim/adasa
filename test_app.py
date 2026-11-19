import unittest
from unittest.mock import patch

import pandas as pd
from streamlit.testing.v1 import AppTest


class BrowserTests(unittest.TestCase):
    def setUp(self):
        self.loader = patch("analysis.load_comparison", side_effect=self.prices)
        self.mock_load = self.loader.start()
        self.addCleanup(self.loader.stop)
        from app import get_prices
        get_prices.clear()
        self.addCleanup(get_prices.clear)
        self.app = AppTest.from_file("app.py", default_timeout=30)

    @staticmethod
    def prices(symbols, period):
        return pd.DataFrame({symbol: [100., 110., 105.] for symbol in symbols},
                            index=pd.date_range("2026-01-01", periods=3))

    def test_controls_and_cache(self):
        app = self.app.run()
        self.assertFalse(app.exception)
        self.assertEqual(self.mock_load.call_count, 1)
        app.number_input[0].set_value(1000.).run()
        app.radio[0].set_value("dark").run()
        self.assertEqual(self.mock_load.call_count, 1)
        app.radio[1].set_value("5y").run()
        app.selectbox[0].set_value("AAPL").run()
        self.assertFalse(app.exception)
        self.assertIn("AAPL", app.subheader[0].value)
        self.assertTrue(any("£1,050.00" in item.value for item in app.markdown))

    def test_duplicate_selection(self):
        app = self.app.run()
        app.selectbox[1].set_value("SPY").run()
        self.assertFalse(app.exception)
        self.assertEqual(app.info[0].value, "Choose two different investments.")

    def test_failed_download_retains_previous_comparison(self):
        app = self.app.run()
        self.mock_load.side_effect = ValueError("Example download failure")
        app.selectbox[0].set_value("AAPL").run()
        self.assertFalse(app.exception)
        self.assertIn("SPY and GLD", app.warning[0].value)
        self.assertEqual(app.subheader[0].value, "SPY and GLD")

    def test_initial_download_failure(self):
        self.mock_load.side_effect = ValueError("Example download failure")
        app = AppTest.from_string(
            'import app\n'
            'def fail(*args):\n    raise ValueError("Example failure")\n'
            'original = app.get_prices\n'
            'try:\n    app.get_prices = fail\n    app.main()\n'
            'finally:\n    app.get_prices = original', default_timeout=30
        ).run()
        self.assertFalse(app.exception)
        self.assertEqual(len(app.error), 1)
        self.assertNotIn("last_comparison", app.session_state)

    def test_small_amount(self):
        app = self.app.run()
        app.number_input[0].set_value(0.01).run()
        self.assertFalse(app.exception)
        self.assertFalse(app.error)

    def test_returning_to_cached_period(self):
        app = self.app.run()
        app.radio[1].set_value("5y").run()
        calls = self.mock_load.call_count
        app.radio[1].set_value("1y").run()
        self.assertFalse(app.exception)
        self.assertEqual(self.mock_load.call_count, calls)

    def test_empty_data_has_no_chart(self):
        app = AppTest.from_string(
            'import app\nimport pandas as pd\n'
            'original = app.get_prices\n'
            'try:\n    app.get_prices = lambda *args: pd.DataFrame()\n    app.main()\n'
            'finally:\n    app.get_prices = original', default_timeout=30
        ).run()
        self.assertFalse(app.exception)
        self.assertEqual(len(app.error), 1)
        self.assertNotIn("last_comparison", app.session_state)


if __name__ == "__main__":
    unittest.main()
