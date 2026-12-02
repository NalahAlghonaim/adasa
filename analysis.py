from math import isclose, isfinite

import pandas as pd
from market_data import get_data_provider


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

def load_prices(symbol, period="1y", start=None, end=None, provider=None):
    provider = provider if provider is not None else get_data_provider()
    return provider.load_prices(symbol, period=period, start=start, end=end)

def load_comparison(symbols, period="1y", start=None, end=None, provider=None):
    if len(symbols) < 2 or len(set(symbols)) != len(symbols):
        raise ValueError("Choose different investments.")
    provider = provider if provider is not None else get_data_provider()
    options = {"period": period}
    if start is not None or end is not None:
        options.update(start=start, end=end)
    series = {symbol: load_prices(symbol, provider=provider, **options) for symbol in symbols}
    combined = pd.DataFrame(series).sort_index()
    data = combined.dropna()
    data.attrs["available_dates"] = {symbol: len(prices) for symbol, prices in series.items()}
    data.attrs["excluded_dates"] = len(combined) - len(data)
    if len(data) < 3:
        raise ValueError("Not enough shared trading dates.")
    data.attrs["currencies"] = {symbol: prices.attrs.get("currency") for symbol, prices in series.items()}
    data.attrs["source"] = provider.source
    return data


def prepare_comparison(data, amount):
    if not isfinite(amount) or amount <= 0:
        raise ValueError("Enter a valid initial investment amount.")
    if data.empty or len(data) < 3:
        raise ValueError("Not enough shared trading dates.")
    if not isinstance(data.index, pd.DatetimeIndex):
        raise ValueError("Prices need trading dates.")
    if data.index.hasnans or not data.index.is_unique or not data.index.is_monotonic_increasing:
        raise ValueError("Prices must have unique dates in date order.")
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


def rolling_returns(values):
    """Return over the previous year for each date, using the last price on or before the date a year earlier."""
    year_ago = values.reindex(values.index - pd.DateOffset(years=1), method="ffill")
    year_ago.index = values.index
    return (values / year_ago - 1).dropna()


def portfolio_allocation(data, weights, amount):
    calculate_portfolio(data, weights, amount)
    starting = pd.Series(weights).reindex(data.columns) * amount
    ending = starting * (data.iloc[-1] / data.iloc[0])
    return pd.DataFrame({
        "Starting weight": pd.Series(weights),
        "Ending weight": ending / ending.sum(),
        f"Starting value ({data.attrs.get('currency', 'GBP')})": starting,
        f"Ending value ({data.attrs.get('currency', 'GBP')})": ending,
    })


def contribution_history(data, amount, monthly, weights=None):
    prepare_comparison(data, amount)
    if not isfinite(monthly) or monthly < 0:
        raise ValueError("Enter a monthly amount of zero or more.")
    if weights is not None:
        calculate_portfolio(data, weights, amount)
    months = data.index.to_period("M")
    deposits = pd.Series(0.0, index=data.index)
    deposits.iloc[0] = amount
    deposits.iloc[1:] = [monthly if months[i] != months[i - 1] else 0.0
                         for i in range(1, len(data))]
    units = data.rdiv(deposits, axis=0).cumsum()
    values = units * data
    if weights is not None:
        values["Portfolio"] = values.mul(pd.Series(weights)).sum(axis=1)
    if not values.map(isfinite).all().all():
        raise ValueError("Enter smaller investment amounts.")
    invested = deposits.cumsum().rename("Money invested")
    if not invested.map(isfinite).all():
        raise ValueError("Enter smaller investment amounts.")
    return values, invested, deposits


def monthly_returns(values):
    calculate_metrics(values)
    if not values.index.is_monotonic_increasing or not values.index.is_unique:
        raise ValueError("Prices must have unique dates in date order.")
    closes = values.resample("ME").last().dropna()
    result = closes.pct_change(fill_method=None)
    result.iloc[0] = closes.iloc[0] / values.iloc[0] - 1
    return result


def contribution_export_frame(values, invested, deposits, data, amount, monthly, weights=None):
    frame = values.rename(columns=lambda symbol: f"{symbol}_value").copy()
    frame["money_invested"] = invested
    frame["deposit"] = deposits
    for symbol in values:
        frame[f"{symbol}_gain"] = values[symbol] - invested
    frame["starting_amount"] = amount
    frame["monthly_amount"] = monthly
    frame["source"] = data.attrs.get("source", "")
    frame["currency"] = data.attrs.get("currency", "GBP")
    frame["fx_source"] = data.attrs.get("fx_source", "")
    frame["currency_basis"] = "Historical exchange rates"
    frame["deposit_timing"] = "Close of first shared trading date in each following month"
    frame["portfolio_weights"] = "; ".join(
        f"{symbol}: {weight:.0%}" for symbol, weight in (weights or {}).items())
    return frame.rename_axis("date")
