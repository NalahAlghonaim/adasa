from math import isfinite

import matplotlib.pyplot as plt
import streamlit as st

from analysis import INVESTMENTS, calculate_metrics, load_comparison
from chart_style import CHART_THEMES, style_chart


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
            metrics = {symbol: calculate_metrics(data[symbol]) for symbol in symbols}
            growth = data / data.iloc[0] * amount
            if not growth.map(isfinite).all().all():
                st.error("Enter a smaller initial investment amount.")
                return
            st.session_state["last_comparison"] = (symbols, period, data)
    except Exception:
        previous = st.session_state.get("last_comparison")
        if previous is None:
            st.error("Could not load this comparison. Try another investment or period.")
            return
        symbols, period, data = previous
        first, second = symbols
        metrics = {symbol: calculate_metrics(data[symbol]) for symbol in symbols}
        growth = data / data.iloc[0] * amount
        if not growth.map(isfinite).all().all():
            st.error("Enter a smaller initial investment amount.")
            return
        st.warning(f"Could not load your selection. Showing the previous comparison: "
                   f"{first} and {second}, {period}.")
    st.subheader(f"{first} and {second}")
    st.caption(f"{data.index[0].date()} to {data.index[-1].date()} · "
               f"{len(data)} shared trading dates")
    charts, summary = st.columns([3, 1.15], gap="large")
    theme = CHART_THEMES[mode]
    drawdowns = data / data.cummax() - 1
    with charts:
        fig, axes = plt.subplots(2, 1, figsize=(10, 6.4), sharex=True)
        try:
            for index, symbol in enumerate(symbols):
                settings = {"color": theme["lines"][index],
                            "linestyle": "-" if index == 0 else "--"}
                axes[0].plot(growth.index, growth[symbol],
                             label=f"{symbol}: £{growth[symbol].iloc[-1]:,.2f}", **settings)
                axes[1].plot(drawdowns.index, drawdowns[symbol] * 100,
                             label=symbol, **settings)
            axes[0].axhline(amount, color=theme["reference"], linestyle=":")
            axes[0].set_title(f"Growth of £{amount:,.2f} in each investment")
            axes[0].set_ylabel("Value (£)")
            axes[1].axhline(0, color=theme["reference"], linestyle=":")
            axes[1].set_title("Decline from previous peak")
            axes[1].set_ylabel("Drawdown (%)")
            axes[1].set_xlabel("Date")
            for ax in axes:
                ax.legend()
            style_chart(fig, axes, mode)
            fig.set_facecolor(theme["background"])
            for ax in axes:
                ax.set_facecolor(theme["background"])
                ax.spines["top"].set_visible(False)
                ax.spines["right"].set_visible(False)
                ax.title.set_fontsize(11)
                ax.title.set_position((0.5, 1.03))
                ax.tick_params(labelsize=9)
            fig.tight_layout(pad=1.0, h_pad=2.5)
            st.pyplot(fig)
        finally:
            plt.close(fig)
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
