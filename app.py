from datetime import date, datetime, timedelta, timezone
from math import isfinite

import pandas as pd
import streamlit as st
from market_data import get_data_provider as get_provider, MarketDataUnavailable
from currency import DEFAULT_CURRENCIES, available_currencies, exchange_rates, convert_prices, currency_prefix, fx_history_frame

from analysis import contribution_export_frame, contribution_history, INVESTMENTS, analyse_daily_returns, annualised_return, calculate_portfolio, load_comparison, portfolio_allocation, prepare_comparison, rolling_returns
from web_ui import explain, headline_text, benchmark_summary, join_names, show_table, apply_theme, comparison_header, overview_cards, metric_table, monthly_view, contribution_cards, data_preview
from scenario import savings_scenario
from plotly_charts import build_contribution_chart, build_comparison_chart, build_return_distribution, build_rolling_chart


PERIOD_LABELS = {"3mo": "3 months", "6mo": "6 months", "1y": "1 year", "5y": "5 years",
                 "max": "Max", "custom": "Custom"}


@st.cache_data(ttl=3600, max_entries=100, show_spinner=False)
def search_investments(query):
    return {symbol: name for symbol, name in INVESTMENTS.items()
            if query.casefold() in f"{symbol} {name}".casefold()}


@st.cache_data(ttl=900, max_entries=40, show_spinner=False)
def get_local_prices(symbols, period, start=None, end=None):
    if start is not None:
        data = load_comparison(symbols, period, start=start, end=end, provider=get_provider())
    else:
        data = load_comparison(symbols, period, provider=get_provider())
    data.attrs["retrieved_at"] = datetime.now(timezone.utc).strftime("%d %b %Y, %H:%M UTC")
    return data


@st.cache_data(ttl=86400, show_spinner=False)
def get_currencies():
    return available_currencies()


@st.cache_data(ttl=3600, max_entries=100, show_spinner=False)
def get_exchange_rates(base, quote, start, end):
    return exchange_rates(base, quote, start, end)


@st.cache_data(ttl=900, max_entries=40, show_spinner=False)
def get_prices(symbols, period, start=None, end=None, currency="GBP"):
    data = get_local_prices(symbols, period, start, end)
    return convert_prices(data, currency, get_exchange_rates)


def choose_investments(names):
    query = st.text_input("Find an investment", placeholder="Company, fund or ticker")
    if query.strip():
        matches = search_investments(query.strip())
        names.update(matches)
        if matches:
            st.caption(f"{len(matches)} matches added to the investment lists.")
        else:
            st.caption("No matches. You can type a ticker into the investments box.")
    options = [f"{symbol} · {label}" for symbol, label in names.items()]
    chosen = st.multiselect("Investments", options, max_selections=5,
                            accept_new_options=True, key="investments",
                            placeholder="Choose 2 to 5 investments")
    symbols = [value.split(" · ", 1)[0].strip().upper() for value in chosen if value.strip()]
    if len(symbols) < 2:
        return None
    for symbol in symbols:
        names.setdefault(symbol, symbol)
    return tuple(symbols)

def choose_currency():
    try:
        currencies = get_currencies()
    except Exception:
        currencies = DEFAULT_CURRENCIES
        st.caption("Currency list unavailable. Showing GBP, SAR and USD.")
    codes = list(dict.fromkeys(["GBP", "SAR", "USD", *sorted(currencies)]))
    if st.session_state.get("display_currency") not in codes:
        st.session_state["display_currency"] = "GBP"
    return st.selectbox("Currency", codes, key="display_currency",
                        help="Prices are converted with the exchange rate from each date.",
                        format_func=lambda code: f"{code} · {currencies.get(code, code)}")


def read_link(names):
    """On first load, take the starting choices from the web address,
    for example ?tickers=SPY,QQQ&period=5y&currency=USD. Anything missing or invalid uses the default."""
    if "investments" in st.session_state:
        return
    params = st.query_params
    tickers = [ticker.strip().upper() for ticker in params.get("tickers", "").split(",") if ticker.strip()]
    tickers = list(dict.fromkeys(tickers))[:5]
    if len(tickers) < 2:
        tickers = ["SPY", "GLD"]
    st.session_state["investments"] = [f"{ticker} · {names[ticker]}" if ticker in names else ticker
                                       for ticker in tickers]
    period = params.get("period", "1y")
    st.session_state["period"] = period if period in PERIOD_LABELS else "1y"
    st.session_state["display_currency"] = params.get("currency", "GBP").upper()
    try:
        amount = float(params.get("amount", "100"))
    except ValueError:
        amount = 100.0
    st.session_state["starting_amount"] = amount if isfinite(amount) and 0.01 <= amount <= 1e12 else 100.0
    today = date.today()
    st.session_state["start_date"] = today - timedelta(days=365)
    st.session_state["end_date"] = today
    try:
        st.session_state["start_date"] = date.fromisoformat(params.get("start", ""))
        st.session_state["end_date"] = date.fromisoformat(params.get("end", ""))
    except ValueError:
        pass


def write_link(choice):
    """Keep the web address in step with the choices, so copying it shares this comparison."""
    link = {"tickers": ",".join(choice["symbols"]), "period": choice["period"],
            "currency": choice["currency"], "amount": f"{choice['amount']:.2f}"}
    if choice["period"] == "custom":
        link.update(start=choice["start"].isoformat(), end=choice["end"].isoformat())
    st.query_params.from_dict(link)


def equal_weights(symbols):
    """Split 100% as evenly as possible, for example 34, 33 and 33."""
    share, extra = divmod(100, len(symbols))
    return {symbol: share + (1 if index < extra else 0) for index, symbol in enumerate(symbols)}


def choose_weights(symbols):
    weights = {}
    with st.expander("Starting weights"):
        for symbol, default in equal_weights(symbols).items():
            weights[symbol] = st.number_input(f"{symbol} (%)", min_value=0, max_value=100,
                                              value=default, step=5, key=f"weight_{symbol}")
    st.caption(f"Total: {sum(weights.values())}%")
    return weights


def sidebar_controls(names):
    """Show the sidebar and return the user's choices, or None if something is missing."""
    with st.sidebar:
        st.subheader("1. Investments")
        symbols = choose_investments(names)
        if symbols is None:
            st.info("Choose 2 to 5 investments to compare.")
            return None
        st.subheader("2. Period and money")
        period = st.radio("Period", list(PERIOD_LABELS), horizontal=True,
                          help="Max uses every date the investments share.",
                          key="period", format_func=PERIOD_LABELS.get)
        start = end = None
        if period == "custom":
            start = st.date_input("Start date", min_value=date(1970, 1, 1), max_value=date.today(),
                                  key="start_date")
            end = st.date_input("End date", min_value=date(1970, 1, 1), max_value=date.today(),
                                key="end_date")
        currency = choose_currency()
        if currency is None:
            st.info("Choose a currency.")
            return None
        amount = st.number_input(f"Starting amount ({currency})", key="starting_amount", min_value=0.01,
                                 step=100.0, format="%.2f")
        st.subheader("3. Portfolio")
        include_portfolio = st.checkbox("Include a portfolio", key="include_portfolio",
                                        help="Splits the starting amount between your investments.")
        weights = choose_weights(symbols) if include_portfolio else equal_weights(symbols)
        benchmark = None
        if include_portfolio:
            benchmark = st.selectbox("Compare with", symbols, key="benchmark",
                                     help="The portfolio is measured against this investment.",
                                     index=symbols.index("SPY") if "SPY" in symbols else 0)
    return {
        "symbols": symbols, "period": period, "start": start, "end": end,
        "currency": currency, "amount": amount, "portfolio": include_portfolio,
        "weights": {symbol: weight / 100 for symbol, weight in weights.items()},
        "label": f"{start} to {end}" if period == "custom" else period,
        "benchmark": benchmark,
    }


def check_choices(choice):
    """Return a message if the choices can't be compared, otherwise None."""
    if choice["period"] == "custom" and choice["start"] >= choice["end"]:
        return "Choose an end date after the start date."
    if len(set(choice["symbols"])) != len(choice["symbols"]):
        return "Choose different investments."
    total = round(sum(choice["weights"].values()) * 100)
    if choice["portfolio"] and total != 100:
        return f"Portfolio weights must add up to 100%. They add up to {total}%."
    if not isfinite(choice["amount"]) or choice["amount"] <= 0:
        return "Enter a valid initial investment amount."
    return None


def load_data(choice):
    """Load prices for the choices. If that fails, fall back to the last comparison in the same currency."""
    try:
        with st.spinner("Loading prices..."):
            data = get_prices(choice["symbols"], choice["period"], choice["start"],
                              choice["end"], choice["currency"])
            prepare_comparison(data, choice["amount"])
    except Exception as error:
        message = str(error) if isinstance(error, ValueError) else "Could not load exchange rates. Try again shortly."
        previous = st.session_state.get("last_comparison")
        if previous is None or previous["data"].attrs.get("currency") != choice["currency"]:
            st.warning(message)
            return None
        st.warning(f"{message} Showing saved results for {join_names(previous['symbols'])}, {previous['label']}.")
        saved_choice = dict(choice)
        for key in ("symbols", "label", "weights", "portfolio", "benchmark"):
            saved_choice[key] = previous[key]
        return previous["data"], saved_choice
    st.session_state["last_comparison"] = {
        "symbols": choice["symbols"], "label": choice["label"], "data": data,
        "weights": choice["weights"], "portfolio": choice["portfolio"],
        "benchmark": choice["benchmark"],
    }
    return data, choice


def calculate_results(data, choice):
    amount, weights = choice["amount"], choice["weights"]
    metrics, growth, drawdowns = prepare_comparison(data, amount)
    display_symbols = list(choice["symbols"])
    if choice["portfolio"]:
        portfolio_metrics, values, declines = calculate_portfolio(data, weights, amount)
        metrics["Portfolio"] = portfolio_metrics
        growth = growth.assign(Portfolio=values)
        drawdowns = drawdowns.assign(Portfolio=declines)
        display_symbols.append("Portfolio")
    annual_returns = {symbol: annualised_return(growth[symbol]) for symbol in display_symbols}
    returns, daily_details, correlation = analyse_daily_returns(growth)
    return {
        "symbols": display_symbols, "metrics": metrics, "growth": growth, "drawdowns": drawdowns,
        "annual_returns": annual_returns, "returns": returns,
        "daily_details": daily_details, "correlation": correlation,
    }


def show_overview(data, choice, results, mode):
    amount, currency = choice["amount"], choice["currency"]
    chart_view = st.segmented_control("Chart view", ["Value", "Percentage change"],
                                      default="Value", required=True, key="chart_view")
    fig = build_comparison_chart(results["growth"], results["drawdowns"], amount, mode, currency)
    if chart_view == "Percentage change":
        for trace in fig.data:
            if trace.yaxis == "y":
                trace.y = (pd.Series(trace.y) / amount - 1).tolist()
                trace.hovertemplate = "%{y:.2%}<extra>%{fullData.name}</extra>"
        fig.layout.annotations[0].text = "Change from the starting value"
        fig.update_yaxes(title_text="Change", tickprefix="", tickformat=".1%", row=1, col=1)
        fig.layout.shapes[0].y0 = fig.layout.shapes[0].y1 = 0
    st.plotly_chart(fig, width="stretch", theme=None, key="comparison_chart",
                    config={"displaylogo": False, "responsive": True,
                            "doubleClick": "reset", "scrollZoom": False,
                            "toImageButtonOptions": {"filename": "adasa_comparison", "scale": 2}})
    explain("**Growth** shows what your starting amount became in each investment.",
            "**Decline from previous peak** shows how far each one was below its highest value so far.",
            "Hover for values, drag to zoom, double click to reset. Click a name in the legend to hide it.")
    metric_table(results["symbols"], results["metrics"], results["annual_returns"])
    if choice["portfolio"]:
        prefix = currency_prefix(currency)
        with st.expander("Portfolio allocation"):
            allocation = portfolio_allocation(data, choice["weights"], amount)
            show_table(allocation.style.format({
                "Starting weight": "{:.1%}", "Ending weight": "{:.1%}",
                f"Starting value ({currency})": prefix + "{:,.2f}", f"Ending value ({currency})": prefix + "{:,.2f}",
            }))
            st.caption("Weights change with prices. No rebalancing.")


def show_contributions(data, choice, mode):
    amount, currency = choice["amount"], choice["currency"]
    weights = choice["weights"] if choice["portfolio"] else None
    st.subheader("Keep adding each month")
    monthly = st.number_input(f"Monthly amount ({currency})", key="monthly_amount", min_value=0.0,
                              value=0.0, step=50.0, format="%.2f")
    st.caption("Add a regular monthly amount.")
    try:
        values, invested, deposits = contribution_history(data, amount, monthly, weights)
    except ValueError as error:
        st.info(str(error))
        return
    st.plotly_chart(build_contribution_chart(values, invested, mode, currency),
                    theme=None, width="stretch", config={"displaylogo": False})
    explain("Deposits are added at the close of the first shared trading date of each following month.",
            "Each investment receives the full deposit. The portfolio splits it by your weights.",
            "**Investment gain** is the ending value minus all deposits.")
    contribution_cards(values, invested, currency)
    summary = pd.DataFrame({
        f"Money invested ({currency})": invested.iloc[-1],
        f"Ending value ({currency})": values.iloc[-1],
        f"Investment gain ({currency})": values.iloc[-1] - invested.iloc[-1],
    })
    show_table(summary.style.format(currency_prefix(currency) + "{:,.2f}"))
    export = contribution_export_frame(values, invested, deposits, data, amount, monthly, weights)
    st.download_button("Contribution history CSV",
                       export.rename_axis("date").to_csv().encode("utf-8"),
                       f"adasa_monthly_contributions_{currency.lower()}.csv", mime="text/csv", on_click="ignore")
    st.caption(f"Values in {currency}, including historical exchange rates.")


def show_returns(choice, results, mode):
    monthly_view(results["growth"], mode, choice["currency"])
    with st.expander("One-year returns over time"):
        rolling = rolling_returns(results["growth"])
        if rolling.empty:
            st.info("Choose a period longer than a year to see this.")
        else:
            st.caption("Each point is the return over the year before that date. "
                       "It shows how steady each investment was.")
            st.plotly_chart(build_rolling_chart(rolling, mode), theme=None, width="stretch",
                            config={"displaylogo": False}, key="rolling_chart")
    with st.expander("Daily returns"):
        daily_rows = []
        for symbol in results["symbols"]:
            detail = results["daily_details"][symbol]
            daily_rows.append({
                "Investment": symbol,
                "Best day": f"{detail['best_day']:.2%}",
                "Best date": str(detail["best_date"].date()),
                "Worst day": f"{detail['worst_day']:.2%}",
                "Worst date": str(detail["worst_date"].date()),
                "Trading intervals": detail["observations"],
            })
        show_table(pd.DataFrame(daily_rows).set_index("Investment"))
        st.plotly_chart(build_return_distribution(results["returns"], mode), theme=None,
                        width="stretch", config={"displaylogo": False},
                        key="return_distribution")
    with st.expander("Correlation"):
        st.caption("Daily returns: +1 move together, -1 move oppositely. "
                   "Blank means unavailable.")
        show_table(results["correlation"].style.format("{:.2f}", na_rep="—"))


def export_columns(data, choice, symbol):
    """Columns shared by both CSV downloads."""
    return {
        "starting_amount": choice["amount"],
        "original_currency": data.attrs["currencies"].get(symbol, "Mixed"),
        "currency": choice["currency"], "currency_basis": "Historical exchange rates",
        "fx_source": data.attrs.get("fx_source", ""),
        "source": data.attrs.get("source", ""),
        "portfolio_weights": "; ".join(f"{key}: {value:.0%}" for key, value in choice["weights"].items())
        if symbol == "Portfolio" else "",
    }


def show_downloads(data, choice, results):
    summary_rows = []
    daily_frames = []
    for symbol in results["symbols"]:
        summary_rows.append({
            "investment": symbol, **results["metrics"][symbol], **results["daily_details"][symbol],
            "start_date": str(data.index[0].date()), "end_date": str(data.index[-1].date()),
            "ending_value": results["growth"][symbol].iloc[-1],
            "annualised_return": results["annual_returns"][symbol],
            "return_basis": "Adjusted returns; no taxes or trading costs",
            **export_columns(data, choice, symbol),
        })
        frame = pd.DataFrame({
            "investment": symbol, "value": results["growth"][symbol],
            "daily_return": results["returns"][symbol].reindex(results["growth"].index),
            "drawdown": results["drawdowns"][symbol],
            **export_columns(data, choice, symbol),
        })
        daily_frames.append(frame.rename_axis("date").reset_index())
    summary_csv = pd.DataFrame(summary_rows).to_csv(index=False).encode("utf-8")
    daily_csv = pd.concat(daily_frames, ignore_index=True).to_csv(index=False).encode("utf-8")

    data_preview(data)
    st.caption("The page address saves your investments, period, currency and starting amount. Copy it to share this comparison.")
    st.subheader("Downloads")
    st.caption("Returns and drawdowns in CSV files use decimals: 0.05 means 5%. "
               "Values include historical exchange rates and exclude taxes and trading costs.")
    tickers = "_".join(symbol.lower() for symbol in choice["symbols"])
    filename = (f"adasa_{tickers}_{choice['currency'].lower()}_"
                f"{data.index[0].date()}_{data.index[-1].date()}")
    st.download_button("Summary CSV", summary_csv, f"{filename}_summary.csv",
                       mime="text/csv", on_click="ignore")
    st.download_button("Daily values CSV", daily_csv, f"{filename}_daily.csv",
                       mime="text/csv", on_click="ignore")
    st.download_button("Exchange rates CSV", fx_history_frame(data).to_csv(index=False).encode("utf-8"),
                       f"{filename}_exchange_rates.csv", mime="text/csv", on_click="ignore")


def show_calculator(currency, mode):
    st.subheader("Savings calculator")
    st.caption("See how savings could grow at a return you choose. This is an example, not a forecast.")
    left, right = st.columns(2)
    starting = left.number_input(f"Starting savings ({currency})", min_value=0.0, value=1000.0, step=100.0,
                                 key="calculator_start")
    monthly = right.number_input(f"Monthly saving ({currency})", min_value=0.0, value=100.0, step=50.0,
                                 key="calculator_monthly")
    years = left.number_input("Years", min_value=1, max_value=60, value=10, key="calculator_years")
    rate = right.number_input("Yearly return (%)", min_value=-50.0, max_value=50.0, value=5.0, step=0.5,
                              key="calculator_rate")
    timing = st.radio("Add money at the", ["End of each month", "Start of each month"], horizontal=True,
                      key="calculator_timing")
    try:
        table = savings_scenario(starting, monthly, int(years), rate / 100, timing.startswith("Start"))
    except ValueError as error:
        st.info(str(error))
        return
    prefix = currency_prefix(currency)
    for column, label in zip(st.columns(3), ["Balance", "Paid in", "Growth"]):
        column.metric(label, f"{prefix}{table[label].iloc[-1]:,.2f}")
    fig = build_contribution_chart(table[["Balance"]], table["Paid in"], mode, currency)
    fig.update_xaxes(title_text="Years")
    st.plotly_chart(fig, theme=None, width="stretch", config={"displaylogo": False}, key="calculator_chart")
    explain("The yearly return is spread evenly, using the monthly rate that compounds to it over 12 months.",
            "Real returns change from year to year. Taxes, fees and inflation are not included.")
    yearly = table.iloc[::12].copy()
    yearly.index = yearly.index.astype(int)
    show_table(yearly.style.format(prefix + "{:,.2f}"), height=300)


def show_method_notes(data):
    with st.expander("How it works"):
        st.markdown(
            "Prices are adjusted for dividends and splits. Comparisons use dates with prices "
            "for every investment. Monthly returns use the last available price each month."
        )
        st.markdown(
            "Each investment starts with the full starting amount. The portfolio splits it "
            "by your chosen weights, with no rebalancing."
        )
        st.markdown(
            "Values include historical exchange rates and exclude taxes and trading costs. "
            "Past performance does not predict future results."
        )
        st.markdown(
            "Exchange rates: Frankfurter daily reference rates. Missing dates use the most recent "
            "earlier rate, up to seven days old. These rates may differ from bank or broker rates."
        )
        if "retrieved_at" in data.attrs:
            st.caption(f"Prices retrieved {data.attrs['retrieved_at']}")


def main():
    st.set_page_config(page_title="Adasa", layout="wide")
    # The switch sits at the bottom of the sidebar, but the colours are needed first.
    mode = "dark" if st.session_state.get("dark_mode") else "light"
    apply_theme(mode)
    st.title("Adasa")
    st.caption("Compare investments")

    try:
        get_provider()
    except MarketDataUnavailable as error:
        st.sidebar.info(str(error))
        return

    names = st.session_state.setdefault("investment_names", dict(INVESTMENTS))
    read_link(names)
    choice = sidebar_controls(names)
    refresh_area = st.sidebar.container()
    st.sidebar.divider()
    st.sidebar.toggle("Dark mode", key="dark_mode")
    if choice is None:
        return
    write_link(choice)
    problem = check_choices(choice)
    if problem:
        st.info(problem)
        return

    if refresh_area.button("Refresh prices"):
        get_local_prices.clear()
        get_prices.clear()
        get_exchange_rates.clear()

    loaded = load_data(choice)
    if loaded is None:
        return
    data, choice = loaded
    results = calculate_results(data, choice)

    comparison_header(choice["symbols"], data, choice["amount"],
                      choice["weights"] if choice["portfolio"] else None)
    st.markdown(headline_text(choice["symbols"], results["metrics"]))
    overview_cards(results["symbols"], results["growth"], results["metrics"], names, choice["currency"],
                   results["annual_returns"])
    if choice["portfolio"]:
        benchmark_summary(results["metrics"], choice["benchmark"])
    overview, contributions, returns_tab, calculator, details = st.tabs(
        ["Overview", "Monthly contributions", "Returns and risk", "Savings calculator", "Data and downloads"])
    with overview:
        show_overview(data, choice, results, mode)
    with contributions:
        show_contributions(data, choice, mode)
    with returns_tab:
        show_returns(choice, results, mode)
    with calculator:
        show_calculator(choice["currency"], mode)
    with details:
        show_downloads(data, choice, results)
    st.divider()
    show_method_notes(data)


if __name__ == "__main__":
    main()
