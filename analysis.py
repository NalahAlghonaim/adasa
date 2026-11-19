from math import isfinite

import pandas as pd
import yfinance as yf


INVESTMENTS = {
    "SPY": "SPDR S&P 500 ETF",
    "QQQ": "Invesco QQQ",
    "VTI": "Vanguard Total Stock Market ETF",
    "BND": "Vanguard Total Bond Market ETF",
    "GLD": "SPDR Gold Shares",
    "AAPL": "Apple", "MSFT": "Microsoft", "NVDA": "NVIDIA",
    "AMZN": "Amazon", "GOOGL": "Alphabet", "META": "Meta",
    "TSLA": "Tesla", "AVGO": "Broadcom", "AMD": "AMD",
    "NFLX": "Netflix", "COST": "Costco", "JPM": "JPMorgan Chase",
    "V": "Visa", "MA": "Mastercard", "WMT": "Walmart",
}

def calculate_metrics(closing_prices):
    closing_prices = closing_prices.dropna()

    if len(closing_prices) < 3:
        raise ValueError("At least three closing prices are needed.")

    if not closing_prices.map(isfinite).all() or (closing_prices <= 0).any():
        raise ValueError("Closing prices must be finite and greater than zero.")

    daily_returns = closing_prices.pct_change(fill_method=None).dropna()

    period_return = closing_prices.iloc[-1] / closing_prices.iloc[0] - 1
    annualised_volatility = daily_returns.std() * (252 ** 0.5)

    running_peak = closing_prices.cummax()
    drawdowns = closing_prices / running_peak - 1
    max_drawdown = drawdowns.min()

    return {
        "period_return": period_return,
        "annualised_volatility": annualised_volatility,
        "max_drawdown": max_drawdown,
    }

def load_prices(symbol, period="1y"):
    prices = yf.Ticker(symbol).history(
        period=period,
        interval="1d",
        auto_adjust=True,
    )

    if prices.empty:
        raise ValueError(f"No price data returned for {symbol}.")

    closing_prices = prices["Close"].dropna()

    if len(closing_prices) < 3:
        raise ValueError(f"Not enough valid closing prices for {symbol}.")

    return closing_prices

def load_comparison(symbols, period):
    data = pd.DataFrame({
        symbol: load_prices(symbol, period=period) for symbol in symbols
    }).dropna()
    if len(data) < 3:
        raise ValueError("Not enough shared trading dates.")
    return data


def prepare_comparison(data, amount):
    if not isfinite(amount) or amount <= 0:
        raise ValueError("Enter a valid initial investment amount.")
    if data.empty or len(data) < 3:
        raise ValueError("Not enough shared trading dates.")
    if data.isna().any().any():
        raise ValueError("Comparison prices must share the same dates.")
    metrics = {symbol: calculate_metrics(data[symbol]) for symbol in data.columns}
    growth = data / data.iloc[0] * amount
    if not growth.map(isfinite).all().all():
        raise ValueError("Enter a smaller initial investment amount.")
    drawdowns = data / data.cummax() - 1
    return metrics, growth, drawdowns
