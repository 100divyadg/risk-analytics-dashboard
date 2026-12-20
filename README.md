# Risk Analytics Dashboard

A full stack dashboard that estimates and visualises **Value at Risk (VaR)** and **Expected Shortfall (ES)** for equity, bond and minimum variance portfolios.

React and D3.js show the results. A Flask REST API serves them from a PostgreSQL database. Tests run automatically with pytest, Vitest and GitHub Actions.

![Dashboard screenshot](docs/dashboard.png)

## What it does

- Calculates VaR and ES with five methods: **historical simulation, normal (parametric), EWMA, Cornish Fisher and extreme value theory** (peaks over threshold with a generalised Pareto fit).
- Backtests a rolling 250 day historical VaR and runs the **Kupiec proportion of failures test**.
- Shows four D3 charts: return distribution with VaR and ES lines, cumulative return, a method comparison, and the backtest with exceptions highlighted.
- Lets you switch portfolio and confidence level (95%, 97.5%, 99%).
- Works with **real market data from a CSV file** (for example a Kaggle stock dataset), or with built in simulated data so it runs out of the box.

## Tech stack

| Layer | Tools |
|---|---|
| Frontend | React 18, D3.js 7, Vite, Vitest |
| Backend | Python, Flask, SQLAlchemy, NumPy, SciPy, pandas, Gunicorn |
| Database | PostgreSQL (SQLite fallback for local development and tests) |
| Testing and CI | pytest, Vitest, GitHub Actions |
| Deployment | Docker and Docker Compose |

## Project structure

```
backend/
  app/
    risk.py        VaR, ES, backtesting and Kupiec test
    data.py        simulated returns, CSV loader for real prices, portfolio construction
    db.py          SQLAlchemy models
    routes.py      REST API
    seed.py        fills the database on first start
  tests/           pytest unit and API tests
frontend/
  src/             React components, D3 charts, API client
.github/workflows/ CI pipeline
scripts/           download_prices.py (Yahoo Finance prices to CSV)
docker-compose.yml PostgreSQL, backend and frontend
```

## Use real market data

By default the app uses simulated data. To use real prices:

1. Download a stock price dataset, for example the **S&P 500 stock data** dataset on Kaggle (file `all_stocks_5yr.csv`). Any CSV with a date, a close price and a ticker column works, and so does a wide CSV with one price column per stock.
2. Save the file as `backend/data/prices.csv` (create the `data` folder).
3. Start the backend with the file path and `RESEED=1`, so it replaces the simulated data:

```bash
# Mac or Linux
cd backend
PRICES_CSV=data/prices.csv RESEED=1 python wsgi.py

# Windows PowerShell
cd backend
$env:PRICES_CSV="data/prices.csv"; $env:RESEED="1"; python wsgi.py
```

The dashboard then shows four portfolios built from the real stocks: equal weight, minimum variance, the most volatile third and the least volatile third. At most 30 stocks with the most complete history are used, with ties broken alphabetically by ticker, so the same file always gives the same selection.

For recent prices, run `pip install yfinance` and then `python scripts/download_prices.py AAPL MSFT JPM` to download them from Yahoo Finance into `backend/data/prices.csv`.

## Run it locally

Backend (uses SQLite by default):

```bash
cd backend
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements-dev.txt   # runtime packages plus pytest
python wsgi.py                   # http://localhost:5000
```

Frontend (in a second terminal):

```bash
cd frontend
npm install
npm run dev                      # http://localhost:5173
```

To use PostgreSQL, set `DATABASE_URL`, for example `postgresql+psycopg2://user:password@localhost:5432/risk`.

The development server listens on this machine only and has the debugger off. Set `FLASK_DEBUG=1` to turn the debugger on, and `HOST=0.0.0.0` only if you need to reach it from another device. Never do both on a shared network, because the debugger can run code.

## Run with Docker

```bash
docker compose up --build
```

Open http://localhost:8080.

To use real prices in Docker, put the CSV in `backend/data` (the folder is mounted into the container) and run:

```bash
PRICES_CSV=data/prices.csv RESEED=1 docker compose up --build
```

Leave out `RESEED=1` on later starts, or the data is replaced each time the backend starts. The backend runs Gunicorn with `--preload`, so the database is seeded once before the workers start.

## Run the tests

```bash
cd backend && python -m pytest -v
cd frontend && npm test
```

## API

| Endpoint | Description |
|---|---|
| `GET /api/health` | Health check |
| `GET /api/portfolios` | List portfolios |
| `GET /api/portfolios/<name>/returns` | Daily and cumulative returns |
| `GET /api/portfolios/<name>/risk?confidence=0.99` | VaR and ES by method, summary statistics, and `skipped`: methods that could not be fitted, with the reason |
| `GET /api/portfolios/<name>/backtest?confidence=0.99&window=250` | Rolling VaR backtest and Kupiec test |

Invalid input returns a JSON error with status 400, and an unknown portfolio returns 404.

## Notes and limitations

- **Default data is simulated.** Returns come from a seeded multivariate Student t model with a stress period, so the project runs without a data licence. Use the real data option above for actual prices.
- **Kaggle datasets are historical,** so they show past risk and not live prices. Check each dataset's licence before sharing it, and do not commit large CSV files to GitHub.
- **Cornish Fisher** breaks down for high kurtosis or skew: the adjusted quantile stops rising steadily and its VaR and ES become meaningless. The backend checks this and leaves the method out (with the reason shown under the method chart) when it happens. The simulated bond portfolio, with excess kurtosis above 10, is an example. ES is the exact tail average, computed by numerical integration.
- **EVT** needs enough threshold exceedances and a confidence above the 90% threshold. Otherwise that method is left out of the response, with the reason.
- This is an educational project and not investment advice.

## Possible next steps

- Upload a CSV from the dashboard instead of setting an environment variable
- Add portfolio weights as user input
- Add Monte Carlo VaR and a conditional coverage backtest

## Author

Divya Dharshini Ganesh Babu
