from math import isfinite

import yfinance as yf
import matplotlib.pyplot as plt
import pandas as pd
from matplotlib.widgets import Button, TextBox, RadioButtons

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


def style_button(button, theme, active):
    button.color = theme["border"] if active else theme["panel"]
    button.hovercolor = theme["border"]
    button.ax.set_facecolor(button.color)
    button.label.set_color(theme["text"])
    for spine in button.ax.spines.values():
        spine.set_color(theme["border"])


def check_calculations():
    example_prices = pd.Series([100.0, 120.0, 90.0])
    metrics = calculate_metrics(example_prices)

    assert abs(metrics["period_return"] - (-0.10)) < 1e-10
    assert abs(metrics["max_drawdown"] - (-0.25)) < 1e-10

    print("Calculation checks passed.")

def main():
    symbols = ["SPY", "GLD"]

    starting_amount = 100.0
    period = "1y"
    mode = "light"
    theme = CHART_THEMES[mode]

    try:
        aligned_prices = load_comparison(symbols, period)
    except Exception as error:
        print(f"Unable to load comparison: {error}")
        return

    fig, (growth_ax, drawdown_ax) = plt.subplots(
        2, 1,
        figsize=(14, 8),
        sharex=True,
    )

    summary_ax = fig.add_axes((0.74, 0.30, 0.24, 0.47))

    period_cache = {(tuple(symbols), period): aligned_prices}
    selector_fig, selector_axes = plt.subplots(1, 2, figsize=(12, 8))
    selector_fig.canvas.manager.set_window_title("Adasa investment selection")
    selector_fig.suptitle("Choose two different investments")
    labels = [f"{ticker}  {name}" for ticker, name in INVESTMENTS.items()]
    selectors = [
        RadioButtons(ax, labels, active=list(INVESTMENTS).index(symbol))
        for ax, symbol in zip(selector_axes, symbols)
    ]
    for index, ax in enumerate(selector_axes):
        ax.set_title(f"Investment {index + 1}")
    selector_fig.subplots_adjust(left=0.04, right=0.97, top=0.90, bottom=0.04, wspace=0.1)

    buttons = {}
    mode_buttons = {}
    selected_period = [period]
    status = fig.text(0.5, 0.025, "", ha="center", fontsize=9)

    def draw_period(data, period):
        aligned_prices = data
        comparison_metrics = {
            symbol: calculate_metrics(data[symbol]) for symbol in symbols
        }
        growth = data / data.iloc[0] * starting_amount
        drawdowns = data / data.cummax() - 1
        growth_ax.clear()
        drawdown_ax.clear()
        for index, symbol in enumerate(symbols):
            color = theme["lines"][index % len(theme["lines"])]
            line_style = "-" if index % 2 == 0 else "--"
            growth_ax.plot(
                growth.index, growth[symbol],
                label=f"{symbol}: £{growth[symbol].iloc[-1]:.2f}",
                color=color, linestyle=line_style,
            )
            drawdown_ax.plot(
                drawdowns.index,
                drawdowns[symbol] * 100,
                label=f"{symbol}: worst {comparison_metrics[symbol]['max_drawdown']:.2%}",
                color=color, linestyle=line_style,
            )

        growth_ax.axhline(starting_amount, color=theme["reference"], linestyle=":", linewidth=1)
        growth_ax.set_title(f"Growth of £{starting_amount:,.2f} in each investment")
        growth_ax.set_ylabel("Value (£)")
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
        fig.subplots_adjust(
            left=0.07, right=0.68, bottom=0.17, top=0.84, hspace=0.30,
        )
        for value, button in buttons.items():
            style_button(button, theme, value == period)
        for value, button in mode_buttons.items():
            style_button(button, theme, value == mode)
        style_button(apply_button, theme, False)
        amount_box.color = theme["panel"]
        amount_box.hovercolor = theme["border"]
        amount_box.ax.set_facecolor(theme["panel"])
        amount_box.text_disp.set_color(theme["text"])
        amount_box.label.set_color(theme["text"])
        amount_box.cursor.set_color(theme["text"])
        for spine in amount_box.ax.spines.values():
            spine.set_color(theme["border"])
        summary_ax.clear()
        summary_ax.set_axis_off()
        summary_ax.set_title(
            "Period summary",
            loc="left",
            color=theme["text"],
            fontsize=12,
        )

        for index, symbol in enumerate(symbols):
            metrics = comparison_metrics[symbol]
            y = 0.88 - index * 0.45

            summary_ax.text(
                0, y, symbol,
                color=theme["lines"][index % len(theme["lines"])],
                fontsize=12, fontweight="bold",
            )
            summary_ax.text(
                0, y - 0.08,
                f"Return: {metrics['period_return']:.2%}\n"
                f"Annualised volatility: {metrics['annualised_volatility']:.2%}\n"
                f"Max drawdown: {metrics['max_drawdown']:.2%}",
                color=theme["text"],
                fontsize=10, linespacing=1.8,
                va="top",
            )
        selector_fig.set_facecolor(theme["background"])
        selector_fig._suptitle.set_color(theme["text"])
        for selector in selectors:
            selector.ax.set_facecolor(theme["panel"])
            selector.ax.title.set_color(theme["text"])
            selector.set_radio_props({"facecolor": theme["lines"][0]})
            for label in selector.labels:
                label.set_color(theme["text"])
            for spine in selector.ax.spines.values():
                spine.set_color(theme["border"])
        selector_fig.canvas.draw_idle()
        fig.canvas.draw_idle()

    def change_investment(index, label):
        candidate = label.split()[0]
        previous = symbols[index]
        if candidate == previous:
            return
        if candidate == symbols[1 - index]:
            status.set_text("Choose two different investments.")
        else:
            status.set_text("Loading prices...")
            fig.canvas.draw_idle()
            fig.canvas.flush_events()
            proposed = symbols.copy()
            proposed[index] = candidate
            key = (tuple(proposed), selected_period[0])
            try:
                if key not in period_cache:
                    data = load_comparison(proposed, selected_period[0])
                    for symbol in proposed:
                        calculate_metrics(data[symbol])
                    period_cache[key] = data
            except Exception as error:
                status.set_text("Could not load selection. Previous chart kept.")
                print(f"Unable to update selection: {error}")
            else:
                symbols[:] = proposed
                status.set_text("")
                draw_period(period_cache[key], selected_period[0])
                return
        selector = selectors[index]
        selector.eventson = False
        selector.set_active(list(INVESTMENTS).index(previous))
        selector.eventson = True
        fig.canvas.draw_idle()

    def apply_amount(event=None):
        nonlocal starting_amount
        try:
            amount = float(amount_box.text.strip())
            if not isfinite(amount) or amount <= 0:
                raise ValueError
            data = period_cache[(tuple(symbols), selected_period[0])]
            scaled = data / data.iloc[0] * amount
            if not scaled.map(isfinite).all().all():
                raise ValueError
        except (ValueError, OverflowError):
            status.set_text("Enter a valid initial investment amount.")
            fig.canvas.draw_idle()
            return
        starting_amount = amount
        status.set_text("")
        draw_period(data, selected_period[0])

    def change_mode(value):
        nonlocal mode, theme
        mode = value
        theme = CHART_THEMES[mode]
        draw_period(period_cache[(tuple(symbols), selected_period[0])], selected_period[0])

    def change_period(period):
        if period == selected_period[0]:
            return
        status.set_text("Loading prices...")
        fig.canvas.draw_idle()
        fig.canvas.flush_events()
        try:
            if (tuple(symbols), period) not in period_cache:
                data = load_comparison(symbols, period)
                period_cache[(tuple(symbols), period)] = data
            draw_period(period_cache[(tuple(symbols), period)], period)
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
        button.on_clicked(
            lambda event, selected=value: change_period(selected)
        )
        buttons[value] = button

    for index, value in enumerate(("light", "dark")):
        button_ax = fig.add_axes((0.73 + index * 0.13, 0.052, 0.12, 0.035))
        button = Button(button_ax, value.title(), color=theme["panel"],
                        hovercolor=theme["border"])
        button.on_clicked(
            lambda event, selected=value: change_mode(selected)
        )
        mode_buttons[value] = button

    amount_ax = fig.add_axes((0.79, 0.20, 0.11, 0.04))
    amount_box = TextBox(amount_ax, "Start (£) ", initial="100")
    apply_ax = fig.add_axes((0.91, 0.20, 0.07, 0.04))
    apply_button = Button(apply_ax, "Apply")
    apply_button.on_clicked(apply_amount)
    amount_box.on_submit(apply_amount)

    for index, selector in enumerate(selectors):
        selector.on_clicked(
            lambda label, index=index: change_investment(index, label)
        )

    draw_period(aligned_prices, period)
    plt.show()


if __name__ == "__main__":
    main()
