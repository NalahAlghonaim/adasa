from math import isfinite

import pandas as pd


def savings_scenario(starting, monthly, years, annual_return, deposit_at_start=False):
    """Project savings month by month. The yearly return is an assumption, not a forecast.

    The yearly return is turned into the monthly rate that compounds to it over 12 months.
    The result has one row per month, indexed by years since the start."""
    if not all(isfinite(value) for value in (starting, monthly, annual_return)):
        raise ValueError("Enter valid numbers.")
    if starting < 0 or monthly < 0 or starting + monthly == 0:
        raise ValueError("Enter a starting amount or a monthly amount.")
    if years < 1 or annual_return <= -1:
        raise ValueError("Enter at least one year and a return above -100%.")
    rate = (1 + annual_return) ** (1 / 12) - 1
    balance = paid_in = starting
    rows = [(0, paid_in, balance)]
    for month in range(1, years * 12 + 1):
        if deposit_at_start:
            balance = (balance + monthly) * (1 + rate)
        else:
            balance = balance * (1 + rate) + monthly
        paid_in += monthly
        rows.append((month / 12, paid_in, balance))
    table = pd.DataFrame(rows, columns=["Year", "Paid in", "Balance"]).set_index("Year")
    table["Growth"] = table["Balance"] - table["Paid in"]
    return table
