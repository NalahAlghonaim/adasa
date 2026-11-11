import yfinance as yf
import matplotlib.pyplot as plt

symbol = "SPY"

prices = yf.Ticker(symbol).history(
    period="1y",
    interval="1d",
    auto_adjust=True,
)

if prices.empty:
    print("No prices returned. Check your connection and try again.")
else:
    print(prices[["Close"]].head())
    print(f"\nLoaded {len(prices)} daily prices for {symbol}.")

    closing_prices = prices["Close"].dropna()

    first_price = closing_prices.iloc[0]
    last_price = closing_prices.iloc[-1]

    period_return = (last_price / first_price - 1) * 100

    print(f"\nFirst adjusted close: ${first_price:.2f}")
    print(f"Last adjusted close:  ${last_price:.2f}")
    print(f"Return over period:   {period_return:.2f}%")

    daily_returns = closing_prices.pct_change(fill_method=None).dropna()

    print("\nFirst five daily returns (%):")
    print((daily_returns.head() * 100).round(2))

    daily_volatility = daily_returns.std()
    annualised_volatility = daily_volatility * (252 ** 0.5)

    print(f"\nAnnualised volatility: {annualised_volatility:.2%}")

    running_peak = closing_prices.cummax()
    drawdowns = closing_prices / running_peak - 1
    max_drawdown = drawdowns.min()

    print(f"Maximum drawdown: {max_drawdown:.2%}")

    fig, ax = plt.subplots(figsize=(10, 5))

    ax.plot(prices.index, prices["Close"], color="#405449")
    ax.set_title(f"{symbol} — one year of adjusted closing prices")
    ax.set_xlabel("Date")
    ax.set_ylabel("Adjusted price (USD)")
    ax.grid(alpha=0.2)

    fig.tight_layout()
    plt.show()