from datetime import date, datetime, timedelta, timezone
from math import isfinite

import pandas as pd
import streamlit as st
from market_data import DATA_PROVIDER
from currency import DEFAULT_CURRENCIES, available_currencies, exchange_rates, convert_prices, currency_prefix, fx_history_frame

from analysis import contribution_export_frame, contribution_history, INVESTMENTS, analyse_daily_returns, annualised_return, calculate_portfolio, load_comparison, portfolio_allocation, prepare_comparison
from web_ui import apply_theme, comparison_header, overview_cards, METRIC_HELP, metric_table, monthly_view, contribution_cards, data_preview
from plotly_charts import build_contribution_chart, build_comparison_chart, build_return_distribution


@st.cache_data(ttl=3600, max_entries=100, show_spinner=False)
def search_investments(query):
    return DATA_PROVIDER.search(query)


@st.cache_data(ttl=900, max_entries=40, show_spinner=False)
def get_local_prices(symbols, period, start=None, end=None):
    if start is not None:
        data = load_comparison(symbols, period, start=start, end=end)
    else:
        data = load_comparison(symbols, period)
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


def main():
    st.set_page_config(page_title="Adasa", layout="wide")
    mode = st.radio("Appearance", ["light", "dark"], horizontal=True,
                    key="appearance")
    apply_theme(mode)
    st.title("Adasa")
    st.caption("Compare investments")
    with st.sidebar:
        st.header("Comparison")
        names = st.session_state.setdefault("investment_names", dict(INVESTMENTS))
        query = st.text_input("Find an investment", placeholder="Company, fund or ticker")
        if query.strip():
            try:
                matches = search_investments(query.strip())
                names.update(matches)
                if matches:
                    st.caption(f"{len(matches)} matches added to the investment lists.")
                if not matches:
                    st.caption("No matches. You can enter a Yahoo Finance ticker below.")
            except Exception:
                matches = {}
                st.caption("Search is unavailable. You can still enter a ticker below.")
        else:
            matches = {}
        options = [f"{symbol} · {label}" for symbol, label in names.items()]
        first = st.selectbox("Investment 1", options, index=list(names).index("SPY"),
                             accept_new_options=True, key="first_investment")
        second = st.selectbox("Investment 2", options, index=list(names).index("GLD"),
                              accept_new_options=True, key="second_investment")
        if first is None or second is None or not first.strip() or not second.strip():
            st.info("Choose two investments to compare.")
            return
        first, second = (value.split(" · ", 1)[0].strip().upper() for value in (first, second))
        for symbol in (first, second):
            names.setdefault(symbol, symbol)
        period = st.radio("Period", ["3mo", "6mo", "1y", "5y", "custom"], index=2,
                          horizontal=True,
                          format_func=lambda value: {
                              "3mo": "3 months", "6mo": "6 months",
                              "1y": "1 year", "5y": "5 years", "custom": "Custom",
                          }[value])
        start = end = None
        if period == "custom":
            today = date.today()
            start = st.date_input("Start date", today - timedelta(days=365),
                                  min_value=date(1970, 1, 1), max_value=today)
            end = st.date_input("End date", today,
                                min_value=date(1970, 1, 1), max_value=today)
        try:
            currencies = get_currencies()
        except Exception:
            currencies = DEFAULT_CURRENCIES
            st.caption("Currency list unavailable. Showing GBP, SAR and USD.")
        codes = list(dict.fromkeys(["GBP", "SAR", "USD", *sorted(currencies)]))
        currency = st.selectbox("Currency", codes, key="display_currency",
                                format_func=lambda code: f"{code} · {currencies.get(code, code)}")
        if currency is None:
            st.info("Choose a currency.")
            return
        prefix = currency_prefix(currency)
        amount = st.number_input(f"Starting amount ({currency})", key="starting_amount", min_value=0.01,
                                 value=100.0, step=100.0, format="%.2f")
        include_portfolio = st.checkbox("Include a portfolio")
        first_weight = 50
        if include_portfolio:
            first_weight = st.slider(f"{first} starting weight (%)", 0, 100, 50)
            st.caption(f"{second}: {100 - first_weight}%")
    if period == "custom" and start >= end:
        st.info("Choose an end date after the start date.")
        return
    if first == second:
        st.info("Choose two different investments.")
        return
    if not isfinite(amount) or amount <= 0:
        st.error("Enter a valid initial investment amount.")
        return
    symbols = (first, second)
    weights = {first: first_weight / 100, second: 1 - first_weight / 100}
    requested_label = f"{start} to {end}" if period == "custom" else period
    if st.sidebar.button("Refresh prices"):
        get_local_prices.clear(symbols, period, start, end)
        get_prices.clear()
        get_exchange_rates.clear()
    try:
        with st.spinner("Loading prices..."):
            data = get_prices(symbols, period, start, end, currency)
            metrics, growth, drawdowns = prepare_comparison(data, amount)
            st.session_state["last_comparison"] = {
                "symbols": symbols, "label": requested_label, "data": data,
                "weights": weights, "portfolio": include_portfolio,
            }
    except Exception:
        previous = st.session_state.get("last_comparison")
        if not isinstance(previous, dict) or previous.get("data").attrs.get("currency") != currency:
            st.error("Could not load prices or exchange rates. Try another currency or period.")
            return
        symbols = previous["symbols"]
        requested_label = previous["label"]
        data = previous["data"]
        weights = previous["weights"]
        include_portfolio = previous["portfolio"]
        first, second = symbols
        try:
            metrics, growth, drawdowns = prepare_comparison(data, amount)
        except ValueError as error:
            st.error(str(error))
            return
        st.warning(f"Could not load your selection. Showing the previous comparison: "
                   f"{first} and {second}, {requested_label}.")
    display_symbols = list(symbols)
    if include_portfolio:
        portfolio_metrics, values, declines = calculate_portfolio(data, weights, amount)
        metrics["Portfolio"] = portfolio_metrics
        growth = growth.assign(Portfolio=values)
        drawdowns = drawdowns.assign(Portfolio=declines)
        display_symbols.append("Portfolio")
    annual_returns = {symbol: annualised_return(growth[symbol])
                      for symbol in display_symbols}
    comparison_header(symbols, data, amount, weights if include_portfolio else None)
    overview_cards(display_symbols, growth, metrics, names, currency)
    overview, contributions, returns_tab, details = st.tabs(
        ["Overview", "Monthly contributions", "Returns and risk", "Data and downloads"])
    with overview:
        chart_view = st.segmented_control("Chart view", ["Value", "Percentage change"],
                                          default="Value", required=True, key="chart_view")
        fig = build_comparison_chart(growth, drawdowns, amount, mode, currency)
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
        metric_table(display_symbols, metrics, annual_returns)
    with contributions:
        st.subheader("Keep adding each month")
        monthly = st.number_input(f"Monthly amount ({currency})", key="monthly_amount", min_value=0.0,
                                  value=0.0, step=50.0, format="%.2f")
        st.caption("Add a regular monthly amount.")
        try:
            contributed_values, invested, deposits = contribution_history(
                data, amount, monthly, weights if include_portfolio else None)
        except ValueError as error:
            st.info(str(error))
        else:
            st.plotly_chart(build_contribution_chart(contributed_values, invested, mode, currency),
                            theme=None, width="stretch", config={"displaylogo": False})
            contribution_cards(contributed_values, invested, currency)
            contribution_summary = pd.DataFrame({
                f"Money invested ({currency})": invested.iloc[-1],
                f"Ending value ({currency})": contributed_values.iloc[-1],
                f"Investment gain ({currency})": contributed_values.iloc[-1] - invested.iloc[-1],
            })
            st.dataframe(contribution_summary.style.format(prefix + "{:,.2f}"), width="stretch")
            contribution_export = contribution_export_frame(
                contributed_values, invested, deposits, data, amount, monthly,
                weights if include_portfolio else None)
            st.download_button("Contribution history CSV",
                contribution_export.rename_axis("date").to_csv().encode("utf-8"),
                f"adasa_monthly_contributions_{currency.lower()}.csv", mime="text/csv", on_click="ignore")
            st.caption(f"Values in {currency}, including historical exchange rates.")
    returns, daily_details, correlation = analyse_daily_returns(growth)
    with returns_tab:
        monthly_view(growth, mode, currency)
    with returns_tab.expander("Daily returns"):
        daily_rows = []
        for symbol in display_symbols:
            detail = daily_details[symbol]
            daily_rows.append({
                "Investment": symbol,
                "Best day": f"{detail['best_day']:.2%}",
                "Best date": str(detail["best_date"].date()),
                "Worst day": f"{detail['worst_day']:.2%}",
                "Worst date": str(detail["worst_date"].date()),
                "Trading intervals": detail["observations"],
            })
        st.dataframe(pd.DataFrame(daily_rows), hide_index=True, width="stretch")
        st.plotly_chart(build_return_distribution(returns, mode), theme=None,
                        width="stretch", config={"displaylogo": False},
                        key="return_distribution")
    with returns_tab.expander("Correlation"):
        st.caption("Daily returns: +1 move together, -1 move oppositely. "
                   "Blank means unavailable.")
        st.dataframe(correlation.style.format("{:.2f}", na_rep="—"), width="stretch")

    if include_portfolio:
        with overview.expander("Portfolio allocation"):
            allocation = portfolio_allocation(data, weights, amount)
            st.dataframe(allocation.style.format({
                "Starting weight": "{:.1%}", "Ending weight": "{:.1%}",
                f"Starting value ({currency})": prefix + "{:,.2f}", f"Ending value ({currency})": prefix + "{:,.2f}",
            }), width="stretch")
            st.caption("Weights change with prices. No rebalancing.")

    export_rows = []
    for symbol in display_symbols:
        row = {"investment": symbol, **metrics[symbol], **daily_details[symbol]}
        row.update(
            start_date=str(data.index[0].date()), end_date=str(data.index[-1].date()),
            starting_amount=amount, ending_value=growth[symbol].iloc[-1],
            currency=currency, currency_basis="Historical exchange rates",
            fx_source=data.attrs.get("fx_source", ""),
            original_currency=data.attrs["currencies"].get(symbol, "Mixed"),
            source=data.attrs.get("source", DATA_PROVIDER.source),
            annualised_return=annual_returns[symbol],
            return_basis="Adjusted returns; no taxes or trading costs",
            portfolio_weights="; ".join(f"{key}: {value:.0%}" for key, value in weights.items())
            if symbol == "Portfolio" else "",
        )
        export_rows.append(row)
    summary_csv = pd.DataFrame(export_rows).to_csv(index=False).encode("utf-8")
    daily_frames = []
    for symbol in display_symbols:
        frame = pd.DataFrame({
            "investment": symbol, "value": growth[symbol],
            "daily_return": returns[symbol].reindex(growth.index),
            "drawdown": drawdowns[symbol],
            "starting_amount": amount,
            "original_currency": data.attrs["currencies"].get(symbol, "Mixed"),
            "currency": currency, "currency_basis": "Historical exchange rates",
            "fx_source": data.attrs.get("fx_source", ""),
            "source": data.attrs.get("source", DATA_PROVIDER.source),
            "portfolio_weights": "; ".join(f"{key}: {value:.0%}" for key, value in weights.items())
            if symbol == "Portfolio" else "",
        })
        daily_frames.append(frame.rename_axis("date").reset_index())
    daily_csv = pd.concat(daily_frames, ignore_index=True).to_csv(index=False).encode("utf-8")
    with details:
        data_preview(data)
        st.subheader("Downloads")
        st.caption("Returns and drawdowns in CSV files use decimals: 0.05 means 5%. "
                   "Values include historical exchange rates and exclude taxes and trading costs.")
        filename = f"adasa_{first.lower()}_{second.lower()}_{currency.lower()}_{data.index[0].date()}_{data.index[-1].date()}"
        st.download_button("Summary CSV", summary_csv, f"{filename}_summary.csv",
                            mime="text/csv", on_click="ignore")
        st.download_button("Daily values CSV", daily_csv, f"{filename}_daily.csv",
                            mime="text/csv", on_click="ignore")
        st.download_button("Exchange rates CSV", fx_history_frame(data).to_csv(index=False).encode("utf-8"),
                            f"{filename}_exchange_rates.csv", mime="text/csv", on_click="ignore")

    st.divider()
    with st.expander("How it works"):
        for label, description in METRIC_HELP.items():
            st.markdown(f"**{label}**: {description}")
        st.markdown(
            "Prices are adjusted for dividends and splits. Comparisons use dates with prices "
            "for both investments. Monthly returns use the last available price each month."
        )
        st.markdown(
            "Each investment starts with the full starting amount. The portfolio splits it "
            "by your chosen weights, with no rebalancing."
        )
        st.markdown(
            "Monthly deposits are added at the close of the first shared trading date of each "
            "following month. Each investment receives the full deposit; the portfolio splits it "
            "by your weights. Investment gain is the ending value minus all deposits."
        )
        st.markdown(
            "Hover to see values, drag to zoom, and double click to reset. "
            "Click a legend name to hide or show a line."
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




if __name__ == "__main__":
    main()
