from pathlib import Path
import pandas as pd
import numpy as np
import yfinance as yf

BASE_DIR = Path(__file__).resolve().parent
DATA_DIR = BASE_DIR / "data"
PERIODS_PER_YEAR = {"1d": 252, "1wk": 52, "1m": 12, "3mo": 4}


# ---------- Ticker normalization ----------
def normalize_ticker(ticker: str, market: str) -> str:
    """Normalize a local CSV stem to a Yahoo Finance ticker."""
    t = ticker.strip().upper()
    if market == "HK":
        num = t.replace(".HK", "")
        if num.isdigit():
            return f"{int(num):04d}.HK"
        return f"{num}.HK"
    return t


# ---------- File listing & loading (local development) ----------
def list_tickers(market: str, interval: str = "1d") -> list[str]:
    folder = BASE_DIR / market / interval
    if not folder.exists():
        return []
    return sorted(p.stem for p in folder.glob("*.csv"))


def load_stock(ticker: str, market: str, interval: str = "1d",
               start: str | None = None, end: str | None = None) -> pd.DataFrame:
    path = BASE_DIR / market / interval / f"{ticker}.csv"
    if not path.exists():
        raise FileNotFoundError(f"No data for {ticker} in {market}/{interval}")
    df = pd.read_csv(path, parse_dates=["Datetime"], index_col="Datetime").sort_index()
    df.index = df.index.tz_localize(None)
    if start:
        df = df.loc[start:]
    if end:
        df = df.loc[:end]
    return df


# ---------- Metrics (local development) ----------
def compute_metrics(df: pd.DataFrame, interval: str = "1d", window: int = 30) -> dict:
    if df.empty or len(df) < 2:
        raise ValueError("Not enough data to compute metrics.")

    returns = df["Adj Close"].pct_change().dropna()
    factor = np.sqrt(PERIODS_PER_YEAR[interval])

    rolling_vol = returns.rolling(window).std() * factor
    annual_vol = returns.std() * factor
    max_dd = (df["Adj Close"] / df["Adj Close"].cummax() - 1).min()
    total_return = df["Adj Close"].iloc[-1] / df["Adj Close"].iloc[0] - 1
    n_years = (df.index[-1] - df.index[0]).days / 365.25
    annual_return = (1 + total_return) ** (1 / n_years) - 1 if n_years > 0 else np.nan

    dd_series = df["Adj Close"] / df["Adj Close"].cummax() - 1
    trough_date = dd_series.idxmin()
    peak_date = df.loc[:trough_date, "Adj Close"].idxmax()

    return {
        "annual_return": annual_return,
        "annual_vol": annual_vol,
        "max_drawdown": max_dd,
        "rolling_vol": rolling_vol,
        "latest_price": df["Adj Close"].iloc[-1],
        "n_observations": len(df),
        "start_date": df.index[0].date(),
        "end_date": df.index[-1].date(),
        "peak_date": peak_date.date(),
        "trough_date": trough_date.date(),
    }


# ---------- Metadata resolution (name + industry) ----------
def fetch_metadata_one(ticker: str, market: str) -> dict:
    """Fetch company name and industry for a single ticker via yfinance."""
    yf_ticker = normalize_ticker(ticker, market)
    try:
        info = yf.Ticker(yf_ticker).info
        name = info.get("longName") or info.get("shortName")
        industry = info.get("industry") or info.get("sector") or "Unknown"
        if not name or name.upper() == yf_ticker.upper():
            name = ticker
        return {"name": name, "industry": industry}
    except Exception:
        return {"name": ticker, "industry": "Unknown"}


def build_metadata_map(tickers: list[str], market: str) -> dict[str, dict]:
    """Fetch metadata for all tickers. Call once and cache at the app level."""
    return {t: fetch_metadata_one(t, market) for t in tickers}


# =====================================================================
# PRE-COMPUTED ARTIFACTS (for deployment)
# =====================================================================
def precompute_all(markets=("HK", "US"), interval="1d", window=30):
    """
    Run locally to generate small pickle files for deployment.
    Saves:
      data/metrics.pkl        -> DataFrame of summary metrics per ticker
      data/rolling_vol.pkl    -> dict of rolling volatility Series
      data/metadata.pkl       -> dict of name + industry per ticker
      data/price_index.pkl    -> dict of normalized price Series (start=100)
    """
    DATA_DIR.mkdir(exist_ok=True)
    metrics_rows = []
    rolling_vol = {}
    metadata = {}
    price_index = {}

    for market in markets:
        tickers = list_tickers(market, interval)
        for t in tickers:
            try:
                df = load_stock(t, market, interval)
                if len(df) < window:
                    continue
                m = compute_metrics(df, interval, window)
                metrics_rows.append({
                    "market": market,
                    "interval": interval,
                    "ticker": t,
                    "annual_return": m["annual_return"],
                    "annual_vol": m["annual_vol"],
                    "max_drawdown": m["max_drawdown"],
                    "latest_price": m["latest_price"],
                    "start_date": m["start_date"],
                    "end_date": m["end_date"],
                    "peak_date": m["peak_date"],
                    "trough_date": m["trough_date"],
                    "n_observations": m["n_observations"],
                })
                rolling_vol[f"{market}|{t}"] = m["rolling_vol"]
                norm = df["Adj Close"] / df["Adj Close"].iloc[0] * 100
                price_index[f"{market}|{t}"] = norm
                metadata[f"{market}|{t}"] = fetch_metadata_one(t, market)
            except Exception as e:
                print(f"[skip] {market}/{t}: {e}")
                continue

    pd.DataFrame(metrics_rows).to_pickle(DATA_DIR / "metrics.pkl")
    pd.to_pickle(rolling_vol, DATA_DIR / "rolling_vol.pkl")
    pd.to_pickle(metadata, DATA_DIR / "metadata.pkl")
    pd.to_pickle(price_index, DATA_DIR / "price_index.pkl")
    print(f"Saved {len(metrics_rows)} tickers to {DATA_DIR}")


def load_artifacts():
    """Load pre-computed artifacts for deployment. Returns None if missing."""
    metrics_path = DATA_DIR / "metrics.pkl"
    if not metrics_path.exists():
        return None
    return {
        "metrics": pd.read_pickle(metrics_path),
        "rolling_vol": pd.read_pickle(DATA_DIR / "rolling_vol.pkl"),
        "metadata": pd.read_pickle(DATA_DIR / "metadata.pkl"),
        "price_index": pd.read_pickle(DATA_DIR / "price_index.pkl"),
    }