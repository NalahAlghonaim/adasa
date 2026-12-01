from datetime import date
from functools import lru_cache
from os import environ
from pathlib import Path
from urllib.parse import quote

import pandas as pd
import requests
from dotenv import load_dotenv


US_EXCHANGES = {"NYSE", "NASDAQ", "NYSE ARCA", "NYSE MKT", "NYSE AMERICAN",
                "AMEX", "ARCA", "BATS", "CBOE BZX", "PINK", "OTC", "OTCBB"}
PERIODS = {"3mo": pd.DateOffset(months=3), "6mo": pd.DateOffset(months=6),
           "1y": pd.DateOffset(years=1), "5y": pd.DateOffset(years=5)}
EARLIEST_DATE = date(1970, 1, 1)


class MarketDataUnavailable(ValueError):
    pass


class TiingoProvider:
    source = "Tiingo adjusted closes"

    def __init__(self, api_key):
        self._api_key = api_key
        self._exchanges = {}

    def _get(self, path, params=None):
        try:
            response = requests.get(
                f"https://api.tiingo.com/tiingo/daily/{path}", params=params,
                headers={"Authorization": f"Token {self._api_key}"}, timeout=(5, 20))
        except requests.RequestException as error:
            raise MarketDataUnavailable("Tiingo is not responding. Try again shortly.") from error
        if response.status_code in (401, 403):
            raise MarketDataUnavailable("Check your Tiingo token and account access.")
        if response.status_code == 429:
            raise MarketDataUnavailable("Tiingo request limit reached. Try again later.")
        if response.status_code == 404:
            raise MarketDataUnavailable("Ticker not found on Tiingo.")
        if not response.ok:
            raise MarketDataUnavailable(f"Tiingo returned an error ({response.status_code}).")
        return response.json()

    def _check_us_listing(self, path):
        # A ticker's exchange rarely changes, so look it up once per ticker.
        if path not in self._exchanges:
            self._exchanges[path] = str(self._get(path).get("exchangeCode", "")).upper()
        if self._exchanges[path] not in US_EXCHANGES:
            raise MarketDataUnavailable("Only US listings are supported.")

    def load_prices(self, symbol, period="1y", start=None, end=None):
        if start is None and end is None:
            end = date.today()
            if period == "max":
                start = EARLIEST_DATE
            elif period in PERIODS:
                start = (pd.Timestamp(end) - PERIODS[period]).date()
            else:
                raise ValueError("Choose a supported period.")
        if start is None or end is None or start >= end:
            raise ValueError("Choose an end date after the start date.")
        path = quote(symbol, safe="")
        self._check_us_listing(path)
        rows = self._get(f"{path}/prices", {
            "startDate": start.isoformat(), "endDate": end.isoformat(),
            "resampleFreq": "daily"})
        frame = pd.DataFrame(rows)
        if frame.empty or not {"date", "adjClose"}.issubset(frame.columns):
            raise MarketDataUnavailable(f"No adjusted prices returned for {symbol}.")
        prices = pd.Series(pd.to_numeric(frame["adjClose"], errors="raise").to_numpy(),
                           index=pd.to_datetime(frame["date"], utc=True).dt.tz_localize(None).dt.normalize(),
                           name="Close").sort_index()
        if len(prices) < 3 or not prices.index.is_unique or prices.isna().any() or (prices <= 0).any():
            raise MarketDataUnavailable(f"Not enough valid adjusted prices for {symbol}.")
        prices.attrs["currency"] = "USD"
        return prices


@lru_cache(maxsize=1)
def get_data_provider():
    load_dotenv(Path(__file__).resolve().with_name(".env"), override=False)
    api_key = environ.get("TIINGO_API_KEY", "").strip()
    if not api_key:
        raise MarketDataUnavailable("Price data is not configured yet.")
    return TiingoProvider(api_key)
