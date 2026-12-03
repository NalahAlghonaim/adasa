# [Adasa](https://nalahalghonaimadasa.streamlit.app/)

A Python web app for comparing the past performance of stocks and funds.

Choose 2 to 5 US-listed investments, a period and a currency to compare growth, returns and risk.

![Adasa savings calculator](images/47_web_savings_calculator_section_dark_mode.png)

## Features

- Growth and drawdown charts over 3 months to the full shared history, or custom dates
- Return, annualised return, volatility, maximum drawdown and correlation
- Weighted portfolio measured against one of the chosen investments
- Monthly contributions, monthly returns and rolling one-year returns
- Historical currency conversion, including GBP, SAR and USD
- Savings calculator in its own section
- CSV downloads, shareable links, and light and dark mode

## Built with

Python 3.12, Streamlit, pandas, Plotly and Matplotlib. Prices come from [Tiingo](https://www.tiingo.com) and exchange rates from [Frankfurter](https://frankfurter.dev).

## Run locally

```bash
git clone https://github.com/NalahAlghonaim/adasa.git
cd adasa
python -m venv venv
source venv/bin/activate
python -m pip install -r requirements.txt
```

Create a `.env` file with a Tiingo API key:

```
TIINGO_API_KEY=your_key
```

Start the app:

```bash
python -m streamlit run app.py --server.address localhost
```

## How it works

- Uses closing prices adjusted for dividends and splits, on dates shared by every investment.
- Converts each price with the latest exchange rate on or before that date, up to 7 days old.
- Volatility is the standard deviation of daily returns × √252.
- Maximum drawdown is the largest fall from a previous peak.
- Annualised return is shown for periods of at least a year.
- Portfolios keep their starting units and are not rebalanced.

## Project structure

| File | Purpose |
|---|---|
| `app.py` | Sections and the investment analysis page |
| `calculator.py` | Savings calculator page |
| `analysis.py` | Returns, risk, portfolio and contribution calculations |
| `market_data.py` | Tiingo prices |
| `currency.py` | Exchange rates and conversion |
| `scenario.py` | Savings calculations |
| `motion.py` | Page animations |
| `plotly_charts.py`, `chart_style.py`, `web_ui.py` | Charts, colours and page layout |
| `main.py` | Earlier Matplotlib desktop version |

## Tests

```bash
python -m unittest
```

The tests use fixed data, so they need no API key or internet connection.

## Limitations

- Taxes, fees and inflation are not included.
- Past performance does not predict future results. This is not financial advice.
