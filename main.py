import yfinance as yf
import matplotlib.pyplot as plt
import pandas as pd
from matplotlib.widgets import Button

CHART_THEMES = {
    "light": {
        "background": "#F5F4EE", "panel": "#FAFAF5",
        "text": "#293C32", "border": "#B5BFB4",
        "grid": "#CDD5CA", "reference": "#788578",
        "lines": ["#355E48", "#7B9463"],
    },
    "dark": {
        "background": "#17212C", "panel": "#1D2B39",
        "text": "#DEE6EF", "border": "#526477",
        "grid": "#405267", "reference": "#8799AD",
        "lines": ["#91B5D5", "#5F87AB"],
    },
}


def style_chart(fig, axes, mode):
    theme = CHART_THEMES[mode]
    fig.set_facecolor(theme["background"])

    for ax in axes:
        ax.set_facecolor(theme["panel"])
        ax.tick_params(colors=theme["text"])
        ax.xaxis.label.set_color(theme["text"])
        ax.yaxis.label.set_color(theme["text"])
        ax.title.set_color(theme["text"])
        ax.grid(color=theme["grid"], alpha=0.4)
        for spine in ax.spines.values():
            spine.set_color(theme["border"])
        legend = ax.get_legend()
        if legend is not None:
            legend.get_frame().set_facecolor(theme["panel"])
            legend.get_frame().set_edgecolor(theme["border"])
            for text in legend.get_texts():
                text.set_color(theme["text"])

    for text in fig.texts:
        text.set_color(theme["text"])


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

period = "1y"
mode = "light"
theme = CHART_THEMES[mode]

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

    period_cache = {period: aligned_prices}
    buttons = {}
    mode_buttons = {}
    selected_period = [period]
    status = fig.text(0.5, 0.025, "", ha="center", fontsize=9)
    fig.text(
        0.5, 0.008,
        "Yahoo Finance · Adjusted daily closes · Before taxes and trading costs",
        ha="center", fontsize=8,
    )

    def draw_period(data, period):
        aligned_prices = data
        comparison_metrics = {
            symbol: calculate_metrics(data[symbol]) for symbol in symbols
        }
        growth = data / data.iloc[0] * 100
        drawdowns = data / data.cummax() - 1
        growth_ax.clear()
        drawdown_ax.clear()
        for index, symbol in enumerate(symbols):
            color = theme["lines"][index % len(theme["lines"])]
            line_style = "-" if index % 2 == 0 else "--"
            growth_ax.plot(
                growth.index, growth[symbol],
                label=f"{symbol}: ${growth[symbol].iloc[-1]:.2f}",
                color=color, linestyle=line_style,
            )
            drawdown_ax.plot(
                drawdowns.index,
                drawdowns[symbol] * 100,
                label=f"{symbol}: worst {comparison_metrics[symbol]['max_drawdown']:.2%}",
                color=color, linestyle=line_style,
            )
    
        growth_ax.axhline(100, color=theme["reference"], linestyle=":", linewidth=1)
        growth_ax.set_title("Growth of $100")
        growth_ax.set_ylabel("Value ($)")
        growth_ax.legend()
        growth_ax.grid(alpha=0.2)
    
        drawdown_ax.axhline(0, color=theme["reference"], linestyle=":", linewidth=1)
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
        style_chart(fig, (growth_ax, drawdown_ax), mode)
        fig.subplots_adjust(left=0.09, right=0.98, bottom=0.17, top=0.82, hspace=0.30)

        for value, button in buttons.items():
            active = value == period
            button.color = theme["border"] if active else theme["panel"]
            button.hovercolor = theme["border"]
            button.ax.set_facecolor(button.color)
            button.label.set_color(theme["text"])
            for spine in button.ax.spines.values():
                spine.set_color(theme["border"])
        for value, button in mode_buttons.items():
            button.color = theme["border"] if value == mode else theme["panel"]
            button.hovercolor = theme["border"]
            button.ax.set_facecolor(button.color)
            button.label.set_color(theme["text"])
            for spine in button.ax.spines.values():
                spine.set_color(theme["border"])
        fig.canvas.draw_idle()

    def change_mode(value):
        global mode, theme
        mode = value
        theme = CHART_THEMES[mode]
        draw_period(period_cache[selected_period[0]], selected_period[0])

    def change_period(period):
        if period == selected_period[0]:
            return
        status.set_text("Loading prices...")
        fig.canvas.draw_idle()
        fig.canvas.flush_events()
        try:
            if period not in period_cache:
                data = pd.DataFrame({
                    symbol: load_prices(symbol, period=period)
                    for symbol in symbols
                }).dropna()
                if len(data) < 3:
                    raise ValueError("Not enough shared trading dates.")
                period_cache[period] = data
            draw_period(period_cache[period], period)
        except Exception as error:
            status.set_text("Could not load this period. Previous chart kept.")
            print(f"Unable to update chart: {error}")
        else:
            selected_period[0] = period
            status.set_text("")
        fig.canvas.draw_idle()

    for index, (label, value) in enumerate([
        ("3 months", "3mo"), ("6 months", "6mo"),
        ("1 year", "1y"), ("5 years", "5y"),
    ]):
        button_ax = fig.add_axes((0.09 + index * 0.13, 0.052, 0.12, 0.035))
        button = Button(
            button_ax, label, color=theme["panel"],
            hovercolor=theme["border"],
        )
        button.label.set_color(theme["text"])
        for spine in button_ax.spines.values():
            spine.set_color(theme["border"])
        button.on_clicked(lambda event, value=value: change_period(value))
        buttons[value] = button

    for index, value in enumerate(("light", "dark")):
        button_ax = fig.add_axes((0.73 + index * 0.13, 0.052, 0.12, 0.035))
        button = Button(button_ax, value.title(), color=theme["panel"],
                        hovercolor=theme["border"])
        button.on_clicked(lambda event, value=value: change_mode(value))
        mode_buttons[value] = button

    draw_period(aligned_prices, period)
    plt.show()
else:
    print("\nNot enough shared trading dates to compare investments.")
