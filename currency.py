from datetime import timedelta
from math import isfinite

import pandas as pd
import requests


API_URL = "https://api.frankfurter.dev/v2"
FX_SOURCE = "Frankfurter daily reference rates"
DEFAULT_CURRENCIES = {"GBP": "British Pound", "SAR": "Saudi Riyal", "USD": "US Dollar"}


def currency_prefix(currency):
    return {"GBP": "£", "USD": "$", "EUR": "€"}.get(currency, f"{currency} ")


def read_api(route, params=None):
    response = requests.get(f"{API_URL}/{route}", params=params, timeout=(5, 20))
    response.raise_for_status()
    return response.json()


def available_currencies():
    rows = read_api("currencies")
    currencies = {row["iso_code"]: row["name"] for row in rows
                  if row.get("type") == "currency" and len(row.get("iso_code", "")) == 3}
    if not currencies:
        raise ValueError("Currency list is unavailable.")
    return currencies


def exchange_rates(base, quote, start, end):
    if base == quote:
        return pd.Series(1.0, index=pd.date_range(start, end), name=f"{base}/{quote}")
    rows = read_api("rates", {"base": base, "quotes": quote,
                            "from": (start - timedelta(days=7)).isoformat(),
                            "to": end.isoformat()})
    records = {}
    for row in rows:
        if row.get("base") != base or row.get("quote") != quote:
            raise ValueError("Unexpected exchange rate currency.")
        day, rate = pd.Timestamp(row["date"]), float(row["rate"])
        if not isfinite(rate) or rate <= 0 or day in records:
            raise ValueError("Invalid exchange rate data.")
        records[day] = rate
    if not records:
        raise ValueError(f"No historical rates for {base} to {quote}.")
    return pd.Series(records, dtype=float, name=f"{base}/{quote}").sort_index()


def convert_prices(data, currency, rate_loader=exchange_rates):
    origins = data.attrs.get("currencies", {})
    data = drop_dates_before_rates(data, currency, rate_loader)
    converted = data.copy()
    rate_table = pd.DataFrame(index=data.index)
    rate_dates = pd.DataFrame(index=data.index)
    loaded = {}
    for symbol in data:
        base = origins.get(symbol)
        if not base:
            raise ValueError(f"Currency is unavailable for {symbol}.")
        if base == currency:
            aligned = pd.Series(1.0, index=data.index)
            dates = pd.Series(data.index, index=data.index)
        else:
            if base not in loaded:
                loaded[base] = rate_loader(base, currency, data.index[0].date(), data.index[-1].date())
            rates = loaded[base]
            if rates.empty or not rates.index.is_unique or not rates.index.is_monotonic_increasing:
                raise ValueError(f"Invalid exchange rate dates for {base}.")
            aligned = rates.reindex(data.index, method="ffill", tolerance=pd.Timedelta(days=7))
            dates = pd.Series(rates.index, index=rates.index).reindex(
                data.index, method="ffill", tolerance=pd.Timedelta(days=7))
        if aligned.isna().any() or not aligned.map(isfinite).all() or (aligned <= 0).any():
            raise ValueError(f"Not enough exchange rate history for {base} to {currency}.")
        converted[symbol] = data[symbol] * aligned
        rate_table[symbol] = aligned
        rate_dates[symbol] = dates
    converted.attrs.update(currency=currency,
                           fx_source=FX_SOURCE if any(base != currency for base in origins.values()) else "No conversion needed",
                           fx_rates=rate_table.to_dict("list"),
                           fx_dates=rate_dates.map(lambda value: value.date().isoformat()).to_dict("list"))
    return converted


def drop_dates_before_rates(data, currency, rate_loader):
    """Exchange rate history starts in 1999, so a long period loses the dates before the first rate."""
    first_rate = None
    for base in set(data.attrs.get("currencies", {}).values()):
        if base and base != currency:
            rates = rate_loader(base, currency, data.index[0].date(), data.index[-1].date())
            if not rates.empty and (first_rate is None or rates.index[0] > first_rate):
                first_rate = rates.index[0]
    if first_rate is None or data.index[0] >= first_rate:
        return data
    trimmed = data[data.index >= first_rate].copy()
    trimmed.attrs = dict(data.attrs, fx_start=first_rate.date().isoformat())
    return trimmed


def fx_history_frame(data):
    frames = []
    for symbol in data:
        frames.append(pd.DataFrame({
            "investment": symbol,
            "original_currency": data.attrs["currencies"][symbol],
            "currency": data.attrs["currency"],
            "rate": data.attrs["fx_rates"][symbol],
            "rate_date": data.attrs["fx_dates"][symbol],
            "source": "No conversion needed" if data.attrs["currencies"][symbol] == data.attrs["currency"] else FX_SOURCE,
        }, index=data.index).rename_axis("date").reset_index())
    return pd.concat(frames, ignore_index=True)
