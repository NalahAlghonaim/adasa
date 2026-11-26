from datetime import timedelta
from math import isclose, isfinite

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

def load_prices(symbol, period="1y", start=None, end=None):
    options = {"interval": "1d", "auto_adjust": True}
    if start is not None or end is not None:
        if start is None or end is None or start >= end:
            raise ValueError("Choose an end date after the start date.")
        options.update(start=start, end=end + timedelta(days=1))
    else:
        options["period"] = period
    prices = yf.Ticker(symbol).history(**options)

    if prices.empty:
        raise ValueError(f"No price data returned for {symbol}.")

    closing_prices = prices["Close"].dropna()

    if len(closing_prices) < 3:
        raise ValueError(f"Not enough valid closing prices for {symbol}.")

    return closing_prices

def load_comparison(symbols, period="1y", start=None, end=None):
    if len(symbols) < 2 or len(set(symbols)) != len(symbols):
        raise ValueError("Choose different investments.")
    options = {"period": period}
    if start is not None or end is not None:
        options.update(start=start, end=end)
    data = pd.DataFrame({
        symbol: load_prices(symbol, **options) for symbol in symbols
    }).dropna().sort_index()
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


def calculate_portfolio(data, weights, amount):
    if set(weights) != set(data.columns):
        raise ValueError("Choose a weight for each investment.")
    if any(not isfinite(value) or value < 0 for value in weights.values()):
        raise ValueError("Weights must be zero or greater.")
    if not isclose(sum(weights.values()), 1.0, abs_tol=1e-9):
        raise ValueError("Weights must add up to 100%.")
    prepare_comparison(data, amount)
    allocations = pd.Series(weights).reindex(data.columns)
    values = (data / data.iloc[0]).mul(allocations).sum(axis=1) * amount
    if not values.map(isfinite).all():
        raise ValueError("Enter a smaller initial investment amount.")
    metrics = calculate_metrics(values)
    drawdowns = values / values.cummax() - 1
    return metrics, values, drawdowns


def analyse_daily_returns(values):
    prepare_comparison(values, 1.0)
    returns = values.pct_change(fill_method=None).dropna()
    details = {}
    for symbol in returns.columns:
        series = returns[symbol]
        details[symbol] = {
            "best_day": series.max(), "best_date": series.idxmax(),
            "worst_day": series.min(), "worst_date": series.idxmin(),
            "observations": len(series),
        }
    correlation = returns.corr()
    for symbol in returns.columns:
        if returns[symbol].nunique() <= 1:
            correlation.loc[symbol, :] = float("nan")
            correlation.loc[:, symbol] = float("nan")
    return returns, details, correlation


def annualised_return(values):
    calculate_metrics(values)
    days = (values.index[-1] - values.index[0]).total_seconds() / 86400
    if days < 365:
        return None
    return (values.iloc[-1] / values.iloc[0]) ** (365.25 / days) - 1


def portfolio_allocation(data, weights, amount):
    calculate_portfolio(data, weights, amount)
    starting = pd.Series(weights).reindex(data.columns) * amount
    ending = starting * (data.iloc[-1] / data.iloc[0])
    return pd.DataFrame({
        "Starting weight": pd.Series(weights),
        "Ending weight": ending / ending.sum(),
        "Starting value (£)": starting,
        "Ending value (£)": ending,
    })
