# Adasa

A Python project for exploring historical market data and comparing investments.

Currently compares SPY and GLD, calculates period return, annualised volatility and maximum drawdown, and plots the growth of $100 on shared trading dates. Data comes from Yahoo Finance through yfinance, using adjusted closing prices.

Development figures are kept in `images/` and committed with the related code changes. These snapshots cover 12 November 2025 to 11 November 2026; a new run uses a rolling one-year window and may produce different results.

First price chart (saved during the earlier single-investment step, added here):

![SPY adjusted closing prices](images/01_spy_adjusted_prices.png)

Comparison of SPY and GLD from a $100 starting value:

![SPY and GLD growth comparison](images/02_spy_gld_growth_comparison.png)

These charts illustrate historical adjusted-price performance before taxes and trading costs; they are not forecasts.
