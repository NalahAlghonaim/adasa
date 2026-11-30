from datetime import timedelta

import yfinance as yf


class YahooFinanceProvider:
    source = "Yahoo Finance adjusted closes"

    def search(self, query):
        quotes = yf.Search(query, max_results=20, news_count=0, lists_count=0,
                           include_cb=False, recommended=0, timeout=10).quotes
        return {
            quote["symbol"]: " · ".join(filter(None, [
                quote.get("shortname") or quote.get("longname") or quote["symbol"],
                quote.get("exchDisp"), quote.get("quoteType"),
            ]))
            for quote in quotes if quote.get("symbol")
        }

    def load_prices(self, symbol, period="1y", start=None, end=None):
        options = {"interval": "1d", "auto_adjust": True}
        if start is not None or end is not None:
            if start is None or end is None or start >= end:
                raise ValueError("Choose an end date after the start date.")
            options.update(start=start, end=end + timedelta(days=1))
        else:
            options["period"] = period
        ticker = yf.Ticker(symbol)
        prices = ticker.history(**options)

        if prices.empty or "Close" not in prices:
            raise ValueError(f"No price data returned for {symbol}.")

        closing_prices = prices["Close"].dropna()
        closing_prices.index = closing_prices.index.tz_localize(None).normalize()

        closing_prices = closing_prices.sort_index()
        if not closing_prices.index.is_unique:
            raise ValueError(f"Duplicate price dates returned for {symbol}.")

        if len(closing_prices) < 3:
            raise ValueError(f"Not enough valid closing prices for {symbol}.")

        currency = ticker.get_history_metadata().get("currency")
        minor_units = {"GBp": ("GBP", 100), "GBX": ("GBP", 100),
                       "ZAc": ("ZAR", 100), "ILA": ("ILS", 100)}
        if currency in minor_units:
            currency, divisor = minor_units[currency]
            closing_prices = closing_prices / divisor
        if not isinstance(currency, str) or len(currency) != 3:
            raise ValueError(f"Currency is unavailable for {symbol}.")
        closing_prices.attrs["currency"] = currency.upper()
        return closing_prices


DATA_PROVIDER = YahooFinanceProvider()
