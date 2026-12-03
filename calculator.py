import streamlit as st

from currency import currency_prefix
from motion import hero, split_bar
from plotly_charts import build_contribution_chart
from scenario import savings_scenario
from web_ui import choose_currency, explain, show_table


def calculator_inputs(currency):
    starting = st.number_input(f"Starting savings ({currency})", min_value=0.0, value=1000.0, step=100.0,
                               key="calculator_start", persist_state="session")
    monthly = st.number_input(f"Monthly saving ({currency})", min_value=0.0, value=100.0, step=50.0,
                              key="calculator_monthly", persist_state="session")
    years = st.slider("Years", min_value=1, max_value=60, value=10, key="calculator_years",
                      persist_state="session")
    rate = st.slider("Yearly return (%)", min_value=-50.0, max_value=50.0, value=5.0, step=0.5,
                     key="calculator_rate", persist_state="session")
    timing = st.radio("Add money at the", ["End of each month", "Start of each month"],
                      key="calculator_timing", persist_state="session")
    return savings_scenario(starting, monthly, years, rate / 100, timing.startswith("Start"))


def main():
    hero("Savings calculator", "See how savings could grow at a return you choose. This is an example, not a forecast.")
    with st.sidebar:
        currency = choose_currency()
    mode = "dark" if st.session_state.get("dark_mode") else "light"
    prefix = currency_prefix(currency)
    inputs, result = st.columns([1, 2], gap="large")
    with inputs:
        st.subheader("Your plan")
        try:
            table = calculator_inputs(currency)
        except ValueError as error:
            st.info(str(error))
            return
    with result:
        final = table.iloc[-1]
        for column, label in zip(st.columns(3), ["Balance", "Paid in", "Growth"]):
            column.metric(label, f"{prefix}{final[label]:,.2f}")
        if final["Growth"] >= 0:
            share = final["Paid in"] / final["Balance"]
            split_bar(share)
            st.caption(f"{share:.0%} of the balance is money you paid in. The rest is growth.")
        fig = build_contribution_chart(table[["Balance"]], table["Paid in"], mode, currency)
        fig.update_xaxes(title_text="Years")
        fig.data[-1].line.update(shape="linear", dash="dot")
        fig.update_layout(transition=dict(duration=500, easing="cubic-in-out"))
        st.plotly_chart(fig, theme=None, width="stretch", config={"displaylogo": False}, key="calculator_chart")
    explain("The yearly return is spread evenly, using the monthly rate that compounds to it over 12 months.",
            "Real returns change from year to year. Taxes, fees and inflation are not included.")
    yearly = table.iloc[::12].copy()
    yearly.index = yearly.index.astype(int)
    show_table(yearly.style.format(prefix + "{:,.2f}"), height=300)


main()
