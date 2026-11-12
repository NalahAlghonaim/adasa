import yfinance as yf
import matplotlib.pyplot as plt
import pandas as pd

def calculate_metrics(closing_prices):
    closing_prices = closing_prices.dropna()

    if len(closing_prices) < 3:
        raise ValueError("At least three closing prices are needed.")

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

def check_calculations():
    example_prices = pd.Series([100.0, 120.0, 90.0])
    metrics = calculate_metrics(example_prices)

    assert abs(metrics["period_return"] - (-0.10)) < 1e-10
    assert abs(metrics["max_drawdown"] - (-0.25)) < 1e-10

    print("Calculation checks passed.")

symbol = "SPY"

prices = yf.Ticker(symbol).history(
    period="1y",
    interval="1d",
    auto_adjust=True,
)

if prices.empty:
    print("No prices returned. Check your connection and try again.")
else:

    check_calculations()


    closing_prices = prices["Close"].dropna()

    metrics = calculate_metrics(closing_prices)
    print(f"\nFirst adjusted close: ${closing_prices.iloc[0]:.2f}")
    print(f"Last adjusted close:  ${closing_prices.iloc[-1]:.2f}")
    print(f"Return over period:   {metrics['period_return']:.2%}")
    print(f"Annualised volatility: {metrics['annualised_volatility']:.2%}")
    print(f"Maximum drawdown: {metrics['max_drawdown']:.2%}")


    fig, ax = plt.subplots(figsize=(10, 5))

    ax.plot(prices.index, prices["Close"], color="#405449")
    ax.set_title(f"{symbol} — one year of adjusted closing prices")
    ax.set_xlabel("Date")
    ax.set_ylabel("Adjusted price (USD)")
    ax.grid(alpha=0.2)

    fig.tight_layout()
    plt.show()

