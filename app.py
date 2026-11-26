from datetime import date, datetime, timedelta, timezone
from math import isfinite

import pandas as pd
import streamlit as st
from market_data import DATA_PROVIDER

from analysis import contribution_history, INVESTMENTS, analyse_daily_returns, annualised_return, calculate_portfolio, load_comparison, portfolio_allocation, prepare_comparison
from chart_style import CHART_THEMES
from plotly_charts import build_contribution_chart, build_comparison_chart, build_return_distribution


@st.cache_data(ttl=3600, max_entries=100, show_spinner=False)
def search_investments(query):
    return DATA_PROVIDER.search(query)


@st.cache_data(ttl=900, max_entries=40, show_spinner=False)
def get_prices(symbols, period, start=None, end=None):
    if start is not None:
        data = load_comparison(symbols, period, start=start, end=end)
    else:
        data = load_comparison(symbols, period)
    data.attrs["retrieved_at"] = datetime.now(timezone.utc).strftime("%d %b %Y, %H:%M UTC")
    return data


def main():
    st.set_page_config(page_title="Adasa", layout="wide")
    mode = st.radio("Appearance", ["light", "dark"], horizontal=True,
                    key="appearance")
    theme = CHART_THEMES[mode]
    st.markdown(f"""<style>
    .stApp, [data-testid="stAppViewContainer"], [data-testid="stHeader"] {{
        background: {theme['background']}; color: {theme['text']};
        color-scheme: {'dark' if mode == 'dark' else 'light'};
    }}
    [data-testid="stSidebar"] {{background: {theme['panel']};}}
    .stApp h1, .stApp h2, .stApp h3, .stApp p, .stApp label,
    .stApp [data-testid="stCaptionContainer"], .stApp [data-testid="stMarkdownContainer"] {{
        color: {theme['text']};
    }}
    .stApp [data-baseweb="select"] > div, .stApp input,
    .stApp [data-testid="stNumberInputContainer"],
    .stApp [data-testid="stNumberInputContainer"] button {{
        background: {theme['panel']}; color: {theme['text']};
        border-color: {theme['border']};
    }}
    [data-baseweb="popover"] ul, [data-baseweb="popover"] li {{
        background: {theme['panel']}; color: {theme['text']};
    }}
    .block-container {{max-width: 1400px; padding-top: 2rem;}}
    [data-testid="stVerticalBlockBorderWrapper"] {{border-color: {theme['border']};}}
    </style>""", unsafe_allow_html=True)
    st.title("Adasa")
    st.caption("Historical investment comparison")
    with st.sidebar:
        st.header("Comparison")
        names = st.session_state.setdefault("investment_names", dict(INVESTMENTS))
        query = st.text_input("Find an investment", placeholder="Company, fund or ticker")
        if query.strip():
            try:
                matches = search_investments(query.strip())
                names.update(matches)
                if not matches:
                    st.caption("No matches. You can enter a Yahoo Finance ticker below.")
            except Exception:
                matches = {}
                st.caption("Search is unavailable. You can still enter a ticker below.")
        else:
            matches = {}
        options = list(names)
        name = lambda symbol: f"{symbol} · {names[symbol]}" if symbol in names else symbol
        first = st.selectbox("Investment 1", options, index=options.index("SPY"),
                             format_func=name, accept_new_options=True, key="first_investment")
        second = st.selectbox("Investment 2", options, index=options.index("GLD"),
                              format_func=name, accept_new_options=True, key="second_investment")
        first, second = first.strip().upper(), second.strip().upper()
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
        amount = st.number_input("Starting amount (£)", min_value=0.01,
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
        get_prices.clear(symbols, period, start, end)
    try:
        with st.spinner("Loading prices..."):
            data = get_prices(symbols, period, start, end)
            metrics, growth, drawdowns = prepare_comparison(data, amount)
            st.session_state["last_comparison"] = {
                "symbols": symbols, "label": requested_label, "data": data,
                "weights": weights, "portfolio": include_portfolio,
            }
    except Exception:
        previous = st.session_state.get("last_comparison")
        if not isinstance(previous, dict):
            st.error("Could not load this comparison. Try another investment or period.")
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
    st.subheader(f"{first} and {second}")
    st.caption(f"{data.index[0].date()} to {data.index[-1].date()} · "
               f"{len(data)} shared trading dates")
    if "retrieved_at" in data.attrs:
        st.caption(f"Prices retrieved {data.attrs['retrieved_at']}")
    if include_portfolio:
        st.caption(f"Portfolio: {weights[first]:.0%} {first}, {weights[second]:.0%} {second}. "
                   "Starting weights, no rebalancing.")
    if len(data) < 30:
        st.caption("Short periods give less reliable risk estimates.")
    charts, summary = st.columns([3, 1.15], gap="large")
    theme = CHART_THEMES[mode]
    with charts:
        fig = build_comparison_chart(growth, drawdowns, amount, mode)
        st.plotly_chart(
            fig, width="stretch", theme=None,
            config={
                "displaylogo": False, "responsive": True,
                "scrollZoom": False, "doubleClick": "reset",
                "modeBarButtonsToRemove": ["select2d", "lasso2d"],
                "toImageButtonOptions": {"filename": "adasa_comparison", "scale": 2},
            },
            key="comparison_chart",
        )
    with summary:
        st.subheader("Period summary")
        for index, symbol in enumerate(display_symbols):
            result = metrics[symbol]
            with st.container(border=True):
                st.markdown(f"### {symbol}")
                st.caption("Combined investments" if symbol == "Portfolio" else names.get(symbol, symbol))
                st.markdown(f"**£{growth[symbol].iloc[-1]:,.2f}** ending value")
                st.markdown(
                    f"Return **{result['period_return']:.2%}**\n\n"
                    f"Annualised volatility **{result['annualised_volatility']:.2%}**\n\n"
                    f"Max drawdown **{result['max_drawdown']:.2%}**"
                )

                if annual_returns[symbol] is not None:
                    st.markdown(f"Annualised return **{annual_returns[symbol]:.2%}**")
    with st.expander("Monthly contributions"):
        monthly = st.number_input("Monthly amount (£)", min_value=0.0,
                                  value=0.0, step=50.0, format="%.2f")
        st.caption("Added at the close of the first shared trading date of each following month. "
                   "Each investment receives the full amount; the portfolio splits it by your weights.")
        try:
            contributed_values, invested, deposits = contribution_history(
                data, amount, monthly, weights if include_portfolio else None)
        except ValueError as error:
            st.info(str(error))
        else:
            st.plotly_chart(build_contribution_chart(contributed_values, invested, mode),
                            theme=None, width="stretch", config={"displaylogo": False})
            contribution_summary = pd.DataFrame({
                "Money invested (£)": invested.iloc[-1],
                "Ending value (£)": contributed_values.iloc[-1],
                "Investment gain (£)": contributed_values.iloc[-1] - invested.iloc[-1],
            })
            st.dataframe(contribution_summary.style.format("£{:,.2f}"), width="stretch")
            contribution_export = contributed_values.copy()
            contribution_export["money_invested_gbp"] = invested
            contribution_export["deposit_gbp"] = deposits
            contribution_export["source"] = data.attrs["source"]
            contribution_export["currency_basis"] = "Asset returns without currency conversion"
            contribution_export["portfolio_weights"] = str(weights) if include_portfolio else ""
            st.download_button("Contribution history CSV",
                contribution_export.rename_axis("date").to_csv().encode("utf-8"),
                "adasa_monthly_contributions.csv", mime="text/csv", on_click="ignore")
            st.caption("The return and risk figures above exclude monthly contributions. "
                       "Pound values exclude exchange rate changes, taxes and trading costs.")
    returns, daily_details, correlation = analyse_daily_returns(growth)
    with st.expander("Daily returns"):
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
    with st.expander("Correlation"):
        st.caption("Daily returns: +1 move together, -1 move oppositely. "
                   "A blank value means correlation could not be calculated.")
        st.dataframe(correlation.style.format("{:.2f}", na_rep="—"), width="stretch")

    if include_portfolio:
        with st.expander("Portfolio allocation"):
            allocation = portfolio_allocation(data, weights, amount)
            st.dataframe(allocation.style.format({
                "Starting weight": "{:.1%}", "Ending weight": "{:.1%}",
                "Starting value (£)": "£{:,.2f}", "Ending value (£)": "£{:,.2f}",
            }), width="stretch")
            st.caption("Weights change as the investments grow. No trades are made to reset them.")

    export_rows = []
    for symbol in display_symbols:
        row = {"investment": symbol, **metrics[symbol], **daily_details[symbol]}
        row.update(
            start_date=str(data.index[0].date()), end_date=str(data.index[-1].date()),
            starting_amount_gbp=amount, illustrated_end_value_gbp=growth[symbol].iloc[-1],
            currency_basis="Asset returns without currency conversion",
            source=data.attrs["source"],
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
            "investment": symbol, "illustrated_value_gbp": growth[symbol],
            "daily_return": returns[symbol].reindex(growth.index),
            "drawdown": drawdowns[symbol],
            "starting_amount_gbp": amount,
            "currency_basis": "Asset returns without currency conversion",
            "source": data.attrs["source"],
            "portfolio_weights": "; ".join(f"{key}: {value:.0%}" for key, value in weights.items())
            if symbol == "Portfolio" else "",
        })
        daily_frames.append(frame.rename_axis("date").reset_index())
    daily_csv = pd.concat(daily_frames, ignore_index=True).to_csv(index=False).encode("utf-8")
    with st.expander("Downloads"):
        st.caption("Returns and drawdowns in CSV files use decimals: 0.05 means 5%. "
                   "Pound values exclude exchange rate changes, taxes and trading costs.")
        filename = f"adasa_{first.lower()}_{second.lower()}_{data.index[0].date()}_{data.index[-1].date()}"
        st.download_button("Summary CSV", summary_csv, f"{filename}_summary.csv",
                            mime="text/csv", on_click="ignore")
        st.download_button("Daily values CSV", daily_csv, f"{filename}_daily.csv",
                            mime="text/csv", on_click="ignore")

    with st.expander("About the calculations"):
        st.markdown(
            "Returns use adjusted closing prices on shared trading dates. "
            "The portfolio starts with your chosen weights and is not rebalanced. "
            "Each comparison line starts with the full amount, not a share of it."
        )
        st.markdown(
            "Annualised return uses the first and last values and elapsed calendar time. "
            "It is shown only for periods of at least a year. "
            "Volatility uses daily returns and 252 trading days per year. "
            "Drawdown measures declines from earlier closing peaks within the period."
        )
        st.markdown(
            "Pound values illustrate asset returns without exchange rate changes. "
            "Taxes and trading costs are excluded. Historical results are not forecasts."
        )



if __name__ == "__main__":
    main()
