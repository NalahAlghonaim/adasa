from html import escape
import currency as exchange
from currency import DEFAULT_CURRENCIES, currency_prefix

import pandas as pd
import streamlit as st

from analysis import monthly_returns
from chart_style import CHART_THEMES
from plotly_charts import build_monthly_chart


METRIC_HELP = {
    "Return": "Price change over the selected dates, excluding monthly deposits.",
    "Volatility": "How much daily returns varied, scaled to a year using 252 trading days.",
    "Max drawdown": "Biggest fall from an earlier closing high during this period.",
    "Annualised return": "Equivalent yearly growth rate. Shown for periods of at least a year.",
}


def apply_theme(mode):
    theme = CHART_THEMES[mode]
    st.markdown(f"""<style>
    .stApp, [data-testid="stAppViewContainer"], [data-testid="stHeader"] {{
        background: {theme['background']}; color: {theme['text']};
        color-scheme: {'dark' if mode == 'dark' else 'light'};
    }}
    [data-testid="stSidebar"] {{
        background: {theme['panel']}; border-right: 1px solid {theme['border']};
    }}
    .stApp h1, .stApp h2, .stApp h3, .stApp p, .stApp label,
    .stApp [data-testid="stCaptionContainer"],
    .stApp [data-testid="stMarkdownContainer"] {{color: {theme['text']};}}
    .stApp [data-baseweb="select"] > div, .stApp input,
    .stApp [data-testid="stNumberInputContainer"],
    .stApp [data-testid="stNumberInputContainer"] button,
    .stApp [data-testid="stDateInput"] > div {{
        background: {theme['panel']}; color: {theme['text']};
        border-color: {theme['border']};
    }}
    .stApp input::placeholder {{color: {theme['reference']}; opacity: 1;}}
    [data-baseweb="popover"] ul, [data-baseweb="popover"] li {{
        background: {theme['panel']}; color: {theme['text']};
    }}
    .stApp button {{color: {theme['text']};}}
    [data-testid="stBaseButton-secondary"],
    [data-testid="stDownloadButton"] button {{
        background: {theme['panel']}; border-color: {theme['border']};
    }}
    [data-testid="stBaseButton-secondary"]:hover,
    [data-testid="stDownloadButton"] button:hover {{
        border-color: {theme['lines'][0]}; background: {theme['background']};
    }}
    [data-baseweb="tab-list"] {{gap: 1rem; border-color: {theme['border']};}}
    [data-baseweb="tab"] {{color: {theme['reference']};}}
    [data-baseweb="tab"][aria-selected="true"] {{color: {theme['text']};}}
    [data-baseweb="tab-highlight"] {{background: {theme['lines'][0]};}}
    [data-testid="stMetric"] {{
        background: {theme['panel']}; border: 1px solid {theme['border']};
        border-radius: 12px; padding: 1rem;
    }}
    [data-testid="stMetricValue"] {{color: {theme['text']}; font-size: 1.65rem;}}
    [data-testid="stMetricDelta"]:has([data-testid="stMetricDeltaIcon-Up"]) {{
        background: {theme['up_background']};
    }}
    [data-testid="stMetricDelta"]:has([data-testid="stMetricDeltaIcon-Up"]),
    [data-testid="stMetricDelta"]:has([data-testid="stMetricDeltaIcon-Up"]) p {{color: {theme['up']};}}
    [data-testid="stMetricDelta"]:has([data-testid="stMetricDeltaIcon-Down"]) {{
        background: {theme['down_background']};
    }}
    [data-testid="stMetricDelta"]:has([data-testid="stMetricDeltaIcon-Down"]),
    [data-testid="stMetricDelta"]:has([data-testid="stMetricDeltaIcon-Down"]) p {{color: {theme['down']};}}
    [data-testid="stSelectbox"] [role="group"],
    [data-testid="stSelectbox"] [role="group"] button,
    [data-testid="stMultiSelect"] .react-aria-ComboBox > [role="group"],
    [data-testid="stMultiSelect"] .react-aria-ComboBox > [role="group"] > button {{
        background: {theme['panel']}; color: {theme['text']}; border-color: {theme['border']};
    }}
    [data-variant="segmented_control"]:not([data-selected]) {{
        background: {theme['panel']}; border-color: {theme['border']};
    }}
    [data-testid="stRadioOption"]:not([data-selected]) > div > div:first-child,
    [data-testid="stCheckbox"] label:not([data-selected]):not(:has([role="switch"])) > div:first-of-type {{
        background: {theme['panel']}; border-color: {theme['reference']};
    }}
    [data-testid="stCheckbox"] label:not([data-selected]):has([role="switch"]) > div:first-of-type {{
        background: {theme['border']};
    }}
    [data-testid="stExpander"] details {{border-color: {theme['border']};}}
    [data-testid="stExpander"] summary,
    [data-testid="stExpander"] summary:hover {{background: {theme['panel']}; color: {theme['text']};}}
    [data-testid="stTable"] table {{border-color: {theme['border']};}}
    [data-testid="stTable"] th, [data-testid="stTable"] td {{
        background: {theme['background']}; color: {theme['text']}; border-color: {theme['border']};
    }}
    [data-testid="stTable"] thead th {{background: {theme['panel']}; color: {theme['reference']};}}
    .block-container {{max-width: 1400px; padding-top: 4.5rem;}}
    .adasa-intro {{margin: .25rem 0 1.5rem; color: {theme['reference']};}}
    [data-testid="stPopoverBody"] {{background: {theme['panel']}; color: {theme['text']};}}
    [data-testid="stPopoverBody"] p {{color: {theme['text']};}}
    [data-testid="stPopover"] button {{background: {theme['panel']}; border-color: {theme['border']};}}
    [data-testid="stTooltipIcon"] svg {{color: {theme['reference']}; stroke: {theme['reference']} !important;}}
    .adasa-chip {{
        display: inline-block; padding: .4rem .75rem; margin: 0 .4rem .5rem 0;
        background: {theme['panel']}; border: 1px solid {theme['border']};
        border-radius: 20px; color: {theme['text']}; font-size: .85rem;
    }}
    .adasa-summary {{
        border-left: 3px solid {theme['lines'][0]}; padding: .65rem 1rem;
        margin: .5rem 0 1rem; background: {theme['panel']};
    }}
    @media (max-width: 700px) {{
        .block-container {{padding: 4.5rem 1rem 1rem;}}
        [data-testid="stMetricValue"] {{font-size: 1.3rem;}}
        [data-baseweb="tab-list"] {{gap: .35rem;}}
    }}
    @media (prefers-reduced-motion: no-preference) {{
        .stApp button {{transition: background .15s ease, border-color .15s ease;}}
    }}
    </style>""", unsafe_allow_html=True)


def join_names(names):
    """SPY, GLD and QQQ"""
    names = list(names)
    if len(names) == 1:
        return names[0]
    return ", ".join(names[:-1]) + " and " + names[-1]


@st.cache_data(ttl=86400, show_spinner=False)
def get_currencies():
    return exchange.available_currencies()


def choose_currency():
    try:
        currencies = get_currencies()
    except Exception:
        currencies = DEFAULT_CURRENCIES
        st.caption("Currency list unavailable. Showing GBP, SAR and USD.")
    codes = list(dict.fromkeys(["GBP", "SAR", "USD", *sorted(currencies)]))
    if st.session_state.get("display_currency") not in codes:
        st.session_state["display_currency"] = "GBP"
    return st.selectbox("Currency", codes, key="display_currency", persist_state="session",
                        help="Analysis prices use the exchange rate from each date.",
                        format_func=lambda code: f"{code} · {currencies.get(code, code)}")


def comparison_header(symbols, data, amount, weights=None):
    prefix = currency_prefix(data.attrs.get("currency", "GBP"))
    st.subheader(join_names(symbols))
    start, end = data.index[0], data.index[-1]
    labels = [f"{start:%d %b %Y} to {end:%d %b %Y}",
              f"{prefix}{amount:,.2f} to start"]
    if weights:
        labels.append(" / ".join(f"{weight:.0%} {symbol}" for symbol, weight in weights.items()))
    chips = "".join(f'<span class="adasa-chip">{escape(label)}</span>' for label in labels)
    st.markdown(chips, unsafe_allow_html=True)
    if len(data) < 30:
        st.caption("Short period: risk figures may vary.")


def overview_cards(symbols, growth, metrics, names, currency="GBP", annual_returns=None):
    prefix = currency_prefix(currency)
    annual_returns = annual_returns or {}
    for column, symbol in zip(st.columns(len(symbols)), symbols):
        with column:
            result = metrics[symbol]
            st.metric(symbol, f"{prefix}{growth[symbol].iloc[-1]:,.2f}",
                      f"{result['period_return']:+.2%}",
                      help=METRIC_HELP["Return"])
            if annual_returns.get(symbol) is not None:
                st.caption(f"{annual_returns[symbol]:+.2%} a year")
            st.caption("Combined investments" if symbol == "Portfolio" else names.get(symbol, symbol))
    st.caption("Ending value · starting amount only")


def explain(*lines):
    """A small button that opens a short explanation."""
    with st.popover("What does this mean?"):
        for line in lines:
            st.markdown(line)


def explain_metrics(*labels):
    explain(*(f"**{label}**: {METRIC_HELP[label]}" for label in labels))


def headline_text(symbols, metrics):
    """Name the best and worst investment in one sentence."""
    best = max(symbols, key=lambda symbol: metrics[symbol]["period_return"])
    worst = min(symbols, key=lambda symbol: metrics[symbol]["period_return"])
    return (f"{best} did best over these dates ({metrics[best]['period_return']:+.1%}) "
            f"and {worst} did worst ({metrics[worst]['period_return']:+.1%}).")


def benchmark_text(portfolio, benchmark, name):
    """Describe the portfolio against the benchmark, using the same metrics as the table."""
    difference = portfolio["period_return"] - benchmark["period_return"]
    if abs(difference) < 0.00005:
        text = f"The portfolio had the same return as {name}"
    else:
        direction = "more" if difference > 0 else "less"
        text = f"The portfolio returned {abs(difference) * 100:.2f} percentage points {direction} than {name}"
    volatility = "lower" if portfolio["annualised_volatility"] < benchmark["annualised_volatility"] else "higher"
    # Drawdowns are negative, so a larger number means a smaller fall.
    fall = "smaller" if portfolio["max_drawdown"] > benchmark["max_drawdown"] else "larger"
    return f"{text}, with {volatility} volatility and a {fall} biggest fall."


def benchmark_summary(metrics, benchmark):
    text = benchmark_text(metrics["Portfolio"], metrics[benchmark], benchmark)
    st.markdown(f'<div class="adasa-summary">{escape(text)}</div>', unsafe_allow_html=True)


def show_table(table, height=None):
    """Show a table in the page colours. st.dataframe stays light in dark mode, so tables use st.table."""
    if height is None:
        st.table(table)
        return
    with st.container(height=height):
        st.table(table)


def metric_table(symbols, metrics, annual_returns):
    rows = []
    for symbol in symbols:
        row = {"Investment": symbol, "Return": metrics[symbol]["period_return"],
               "Volatility": metrics[symbol]["annualised_volatility"],
               "Max drawdown": metrics[symbol]["max_drawdown"]}
        if any(value is not None for value in annual_returns.values()):
            row["Annualised return"] = annual_returns[symbol]
        rows.append(row)
    table = pd.DataFrame(rows).set_index("Investment")
    show_table(table.style.format("{:.2%}", na_rep="Not shown"))
    explain_metrics(*METRIC_HELP)


def monthly_view(growth, mode, currency="GBP"):
    st.subheader("Month by month")
    if st.session_state.get("monthly_investment") not in growth.columns:
        st.session_state["monthly_investment"] = growth.columns[0]
    symbol = st.selectbox("Investment", list(growth.columns), key="monthly_investment")
    returns = monthly_returns(growth[symbol])
    if returns.empty:
        st.info("Choose a longer period to see monthly returns.")
        return
    st.caption("The first and last months may be incomplete.")
    st.plotly_chart(build_monthly_chart(returns, mode), theme=None, width="stretch",
                    config={"displaylogo": False}, key="monthly_chart")
    positive = int((returns > 0).sum())
    negative = int((returns < 0).sum())
    flat = int((returns == 0).sum())
    columns = st.columns(3)
    columns[0].metric("Positive months", positive)
    columns[1].metric("Negative months", negative)
    columns[2].metric("Flat months", flat)
    table = returns.rename("Return").to_frame()
    table.index = table.index.strftime("%b %Y")
    show_table(table.style.format("{:.2%}"), height=300)
    export = returns.rename("return").to_frame().assign(currency=currency)
    st.download_button("Monthly returns CSV", export.to_csv().encode("utf-8"),
                        f"adasa_{symbol.lower()}_{currency.lower()}_monthly_returns.csv", mime="text/csv",
                        on_click="ignore")


def contribution_cards(values, invested, currency="GBP"):
    prefix = currency_prefix(currency)
    if st.session_state.get("contribution_summary") not in values.columns:
        st.session_state["contribution_summary"] = values.columns[0]
    symbol = st.selectbox("Show totals for", list(values.columns), key="contribution_summary")
    ending = values[symbol].iloc[-1]
    total = invested.iloc[-1]
    columns = st.columns(3)
    columns[0].metric("Money invested", f"{prefix}{total:,.2f}")
    columns[1].metric("Ending value", f"{prefix}{ending:,.2f}")
    columns[2].metric("Investment gain", f"{prefix}{ending - total:,.2f}")


def data_preview(data):
    st.subheader("Prices used")
    st.caption(f"Adjusted prices in {data.attrs.get('currency', 'GBP')}.")
    tail = st.checkbox("Newest first", value=True)
    shown = data.sort_index(ascending=not tail).copy()
    shown.index = shown.index.strftime("%d %b %Y")
    show_table(shown.style.format("{:,.4f}"), height=300)
    st.caption(data.attrs.get("source", ""))
    coverage_note(data)


def coverage_note(data):
    counts = data.attrs.get("available_dates", {})
    excluded = data.attrs.get("excluded_dates", 0)
    if counts:
        rows = [{"Investment": symbol, "Available dates": count,
                 "Dates used": len(data)} for symbol, count in counts.items()]
        show_table(pd.DataFrame(rows).set_index("Investment"))
    if excluded:
        st.caption(f"{excluded} dates were left out because not every investment had a price, "
                   "for example before a fund started. "
                   "Prices are compared by local trading date; exchanges may close at different times.")
    else:
        st.caption("Every investment has prices for every date shown.")
    if data.attrs.get("fx_start"):
        st.caption(f"Exchange rates start on {data.attrs['fx_start']}, so earlier prices were left out.")
