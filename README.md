# Adasa

A Python app for comparing historical investment performance. Still in development.

Choose two investments, a period and a starting amount to compare growth, returns and risk.

## Run locally

With the virtual environment activated:

```bash
python -m pip install -r requirements.txt
python -m streamlit run app.py
```

Prices come from Yahoo Finance through yfinance. Currency conversion is not included yet.
