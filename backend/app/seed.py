from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session

from .data import (
    build_portfolios,
    build_portfolios_from_prices,
    load_prices_csv,
    simulate_asset_returns,
)
from .db import DailyReturn, Portfolio


def _load_portfolios(prices_csv: str | None) -> dict:
    if prices_csv:
        return build_portfolios_from_prices(load_prices_csv(prices_csv))
    return build_portfolios(simulate_asset_returns())


def seed_if_empty(engine, prices_csv: str | None = None, force: bool = False) -> bool:
    """Fill the database with portfolios if it has none, or replace them when force is True.

    Uses real prices when prices_csv is given, and simulated data otherwise.
    Returns True if the database was filled.
    """
    with Session(engine) as session:
        existing = session.scalar(select(func.count()).select_from(Portfolio))
        if existing and not force:
            return False
        portfolios = _load_portfolios(prices_csv)
        if existing:
            session.execute(delete(DailyReturn))
            session.execute(delete(Portfolio))
        for name, (description, series) in portfolios.items():
            portfolio = Portfolio(name=name, description=description)
            portfolio.returns = [
                DailyReturn(date=d.strftime("%Y-%m-%d"), value=float(v))
                for d, v in series.items()
            ]
            session.add(portfolio)
        session.commit()
        return True
