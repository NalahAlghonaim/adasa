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

symbols = ["SPY", "GLD"]

period_options = {
    "1": "3mo",
    "2": "6mo",
    "3": "1y",
    "4": "5y",
}

print("\nChoose a period:")
print("1. Three months")
print("2. Six months")
print("3. One year")
print("4. Five years")

choice = input("Enter 1–4 [default: 3]: ").strip()

while choice and choice not in period_options:
    choice = input("Please enter 1, 2, 3 or 4: ").strip()

period = period_options.get(choice, "1y")

price_series = {}

for symbol in symbols:
    try:
        closing_prices = load_prices(symbol, period=period)
        metrics = calculate_metrics(closing_prices)
        price_series[symbol] = closing_prices
    except ValueError as error:
        print(f"Unable to analyse {symbol}: {error}")
        continue
    else:
        print(f"\n{symbol}")
        print(f"Period: {closing_prices.index[0].date()} to "
              f"{closing_prices.index[-1].date()}")
        print(f"Return: {metrics['period_return']:.2%}")
        print(f"Annualised volatility: {metrics['annualised_volatility']:.2%}")
        print(f"Maximum drawdown: {metrics['max_drawdown']:.2%}")

if len(price_series) == len(symbols):
    aligned_prices = pd.DataFrame(price_series).dropna()
else:
    aligned_prices = pd.DataFrame()
    print("\nComparison skipped because some investments could not be loaded.")


if len(aligned_prices) >= 3:

    comparison_metrics = {}

    for symbol in symbols:
        comparison_metrics[symbol] = calculate_metrics(
            aligned_prices[symbol]
        )

    summary = pd.DataFrame(comparison_metrics).T

    print("\nComparison on shared trading dates:")
    print(summary.to_string(float_format=lambda value: f"{value:.2%}"))
    print("\nPrices on shared trading dates:")
    print(aligned_prices.head())
    print(f"\nShared trading dates: {len(aligned_prices)}")

    growth = aligned_prices / aligned_prices.iloc[0] * 100

    drawdowns = aligned_prices / aligned_prices.cummax() - 1

    fig, (growth_ax, drawdown_ax) = plt.subplots(
        2, 1,
        figsize=(10, 8),
        sharex=True,
    )

    for symbol in symbols:
        growth_ax.plot(
            growth.index, growth[symbol],
            label=f"{symbol}: ${growth[symbol].iloc[-1]:.2f}",
        )
        drawdown_ax.plot(
            drawdowns.index,
            drawdowns[symbol] * 100,
            label=f"{symbol}: worst {comparison_metrics[symbol]['max_drawdown']:.2%}",
        )

    growth_ax.axhline(100, color="grey", linestyle="--", linewidth=1)
    growth_ax.set_title("Growth of $100")
    growth_ax.set_ylabel("Value ($)")
    growth_ax.legend()
    growth_ax.grid(alpha=0.2)

    drawdown_ax.axhline(0, color="grey", linestyle="--", linewidth=1)
    drawdown_ax.set_title("Decline from previous peak")
    drawdown_ax.set_xlabel("Date")
    drawdown_ax.set_ylabel("Drawdown (%)")
    drawdown_ax.legend()
    drawdown_ax.grid(alpha=0.2)

    start_date = aligned_prices.index[0].date()
    end_date = aligned_prices.index[-1].date()
    period_labels = {"3mo": "Three months", "6mo": "Six months",
                     "1y": "One year", "5y": "Five years"}

    fig.suptitle(
        f"{' and '.join(symbols)} — {period_labels.get(period, period)}\n"
        f"{start_date} to {end_date} · {len(aligned_prices)} shared trading dates"
    )
    fig.text(
        0.5, 0.015,
        "Yahoo Finance · Adjusted daily closes · Before taxes and trading costs",
        ha="center", fontsize=9,
    )
    fig.tight_layout(rect=(0, 0.04, 1, 0.93))
    plt.show()
else:
    print("\nNot enough shared trading dates to compare investments.")
