from pathlib import Path
from curl_cffi import requests as curl_requests
import pandas as pd
import numpy as np
import yfinance as yf
import time
import random

BASE_DIR = Path(__file__).resolve().parent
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


# ---------- File listing & loading ----------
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


# ---------- Metrics ----------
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
    yf_ticker = normalize_ticker(ticker, market)
    try:
        session = curl_requests.Session(impersonate="chrome")
        info = yf.Ticker(yf_ticker, session=session).info
        name = info.get("longName") or info.get("shortName")
        industry = info.get("industry") or info.get("sector") or "Unknown"
        if not name or name.upper() == yf_ticker.upper():
            name = ticker
        return {"name": name, "industry": industry}
    except Exception:
        return {"name": ticker, "industry": "Unknown"}

def fetch_metadata_one(ticker: str, market: str, max_retries: int = 3) -> dict:
    yf_ticker = normalize_ticker(ticker, market)
    for attempt in range(max_retries + 1):
        try:
            session = curl_requests.Session(impersonate="chrome")
            info = yf.Ticker(yf_ticker, session=session).info
            name = info.get("longName") or info.get("shortName")
            industry = info.get("industry") or info.get("sector") or "Unknown"
            if not name or name.upper() == yf_ticker.upper():
                name = ticker
            return {"name": name, "industry": industry}
        except Exception as e:
            if "RateLimit" in type(e).__name__ or "429" in str(e):
                if attempt < max_retries:
                    sleep_for = 5 * (2 ** attempt) + random.uniform(0, 1)
                    time.sleep(sleep_for)
                    continue
            return {"name": ticker, "industry": "Unknown"}
    return {"name": ticker, "industry": "Unknown"}


def build_metadata_map(tickers: list[str], market: str) -> dict[str, dict]:
    result = {}
    for i, t in enumerate(tickers):
        result[t] = fetch_metadata_one(t, market)
        if i < len(tickers) - 1:
            time.sleep(0.5)  # pace requests
    return result