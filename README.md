<<<<<<< HEAD
# hk-stocks-portfolio-metrics
=======
# Stocks Portfolio Dashboard

An interactive Streamlit dashboard for exploring risk metrics of Hong Kong and US equities.

## What it does
- **Single Ticker**: view annualized return, volatility, maximum drawdown, rolling volatility, and an adjusted-close price chart with the drawdown period shaded.
- **Compare Two**: compare two companies side by side with metric cards, a normalized price chart, and overlaid rolling volatility.
- **Compare by Industry**: select an industry and see a risk–return scatter of all tickers in that group, colored by max drawdown.

## Data
Historical OHLCV data from the Kaggle **Global Markets OHLCV** dataset (`benjaminpo/finance-dataset`), stored locally under `HK/` and `US/`. The dataset is refreshed daily on Kaggle; this repository does not commit the raw CSVs.

## Metrics
| Metric | Formula |
|---|---|
| Annualized return | `(end / start) ^ (1 / years) - 1` |
| Annualized volatility | `std(returns) × sqrt(periods_per_year)` |
| Maximum drawdown | `min(price / cummax(price) - 1)` |

`periods_per_year`: 252 for daily, 52 for weekly, 12 for monthly, 4 for quarterly. All return calculations use `Adj Close` (dividend and split adjusted), not `Close`.

## Run locally
```bash
pip install -r requirements.txt
streamlit run app.py
>>>>>>> 9ea7d0f1553d489e3f46ca35d83d71398bcbf566
