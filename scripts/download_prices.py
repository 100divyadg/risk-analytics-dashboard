"""Download recent daily prices from Yahoo Finance into backend/data/prices.csv.

Usage:
    pip install yfinance
    python scripts/download_prices.py
    python scripts/download_prices.py AAPL MSFT JPM GS XOM

This needs internet access on your own computer. Then run the backend with:
    PRICES_CSV=data/prices.csv RESEED=1 python wsgi.py        (Mac or Linux)
    $env:PRICES_CSV="data/prices.csv"; $env:RESEED="1"; python wsgi.py   (Windows PowerShell)
"""

import sys
from pathlib import Path

import yfinance as yf

DEFAULT = ["AAPL", "MSFT", "GOOGL", "AMZN", "JPM", "GS", "XOM", "JNJ", "PG", "KO", "TLT", "IEF"]


def main() -> None:
    tickers = sys.argv[1:] or DEFAULT
    data = yf.download(tickers, period="5y", auto_adjust=True, progress=False)["Close"]
    out = Path(__file__).resolve().parent.parent / "backend" / "data"
    out.mkdir(exist_ok=True)
    data.dropna(how="all").to_csv(out / "prices.csv", index_label="Date")
    print(f"Saved {data.shape[0]} rows for {data.shape[1]} tickers to {out / 'prices.csv'}")


if __name__ == "__main__":
    main()
