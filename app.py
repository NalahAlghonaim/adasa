from math import isfinite

import streamlit as st

from analysis import INVESTMENTS, load_comparison, prepare_comparison
from chart_style import CHART_THEMES
from plotly_charts import build_comparison_chart


@st.cache_data(ttl=900, max_entries=40, show_spinner=False)
def get_prices(symbols, period):
    return load_comparison(symbols, period)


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
        options = list(INVESTMENTS)
        name = lambda symbol: f"{symbol} · {INVESTMENTS[symbol]}"
        first = st.selectbox("Investment 1", options, format_func=name)
        second = st.selectbox("Investment 2", options, index=4, format_func=name)
        period = st.radio("Period", ["3mo", "6mo", "1y", "5y"], index=2,
                          horizontal=True,
                          format_func=lambda value: {
                              "3mo": "3 months", "6mo": "6 months",
                              "1y": "1 year", "5y": "5 years",
                          }[value])
        amount = st.number_input("Starting amount (£)", min_value=0.01,
                                 value=100.0, step=100.0, format="%.2f")
    if first == second:
        st.info("Choose two different investments.")
        return
    if not isfinite(amount) or amount <= 0:
        st.error("Enter a valid initial investment amount.")
        return
    symbols = (first, second)
    try:
        with st.spinner("Loading prices..."):
            data = get_prices(symbols, period)
            metrics, growth, drawdowns = prepare_comparison(data, amount)
            st.session_state["last_comparison"] = (symbols, period, data)
    except Exception:
        previous = st.session_state.get("last_comparison")
        if previous is None:
            st.error("Could not load this comparison. Try another investment or period.")
            return
        symbols, period, data = previous
        first, second = symbols
        try:
            metrics, growth, drawdowns = prepare_comparison(data, amount)
        except ValueError as error:
            st.error(str(error))
            return
        st.warning(f"Could not load your selection. Showing the previous comparison: "
                   f"{first} and {second}, {period}.")
    st.subheader(f"{first} and {second}")
    st.caption(f"{data.index[0].date()} to {data.index[-1].date()} · "
               f"{len(data)} shared trading dates")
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
        for index, symbol in enumerate(symbols):
            result = metrics[symbol]
            with st.container(border=True):
                st.markdown(f"### {symbol}")
                st.caption(INVESTMENTS[symbol])
                st.markdown(f"**£{growth[symbol].iloc[-1]:,.2f}** ending value")
                st.markdown(
                    f"Return **{result['period_return']:.2%}**\n\n"
                    f"Annualised volatility **{result['annualised_volatility']:.2%}**\n\n"
                    f"Max drawdown **{result['max_drawdown']:.2%}**"
                )



if __name__ == "__main__":
    main()
