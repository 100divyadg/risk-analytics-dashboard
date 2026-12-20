from flask import Blueprint, current_app, jsonify, request
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from . import risk
from .db import DailyReturn, Portfolio, get_portfolio

api = Blueprint("api", __name__, url_prefix="/api")


def _confidence() -> float:
    try:
        value = float(request.args.get("confidence", 0.99))
    except ValueError:
        raise ValueError("confidence must be a number")
    if not 0.9 <= value <= 0.999:
        raise ValueError("confidence must be between 0.9 and 0.999")
    return value


def _load(name: str):
    with Session(current_app.extensions["engine"]) as session:
        portfolio = get_portfolio(session, name)
        if portfolio is None:
            return None
        dates = [r.date for r in portfolio.returns]
        values = [r.value for r in portfolio.returns]
        return portfolio.name, portfolio.description, dates, values


@api.errorhandler(ValueError)
def bad_request(error):
    return jsonify({"error": str(error)}), 400


@api.get("/health")
def health():
    return jsonify({"status": "ok"})


@api.get("/portfolios")
def list_portfolios():
    query = (
        select(
            Portfolio.name,
            Portfolio.description,
            func.count(DailyReturn.id),
            func.min(DailyReturn.date),
            func.max(DailyReturn.date),
        )
        .outerjoin(DailyReturn, DailyReturn.portfolio_id == Portfolio.id)
        .group_by(Portfolio.id, Portfolio.name, Portfolio.description)
        .order_by(Portfolio.name)
    )
    with Session(current_app.extensions["engine"]) as session:
        out = [
            {
                "name": name,
                "description": description,
                "observations": count,
                "start": start,
                "end": end,
            }
            for name, description, count, start, end in session.execute(query)
        ]
    return jsonify(out)


@api.get("/portfolios/<name>/returns")
def returns(name):
    loaded = _load(name)
    if loaded is None:
        return jsonify({"error": "portfolio not found"}), 404
    _, _, dates, values = loaded
    cumulative, level = [], 1.0
    for v in values:
        level *= 1 + v
        cumulative.append(level - 1)
    return jsonify({"dates": dates, "returns": values, "cumulative": cumulative})


@api.get("/portfolios/<name>/risk")
def portfolio_risk(name):
    confidence = _confidence()
    loaded = _load(name)
    if loaded is None:
        return jsonify({"error": "portfolio not found"}), 404
    _, description, _, values = loaded
    results, skipped = risk.run_methods(values, confidence)
    return jsonify(
        {
            "portfolio": name,
            "description": description,
            "confidence": confidence,
            "methods": [r.as_dict() for r in results],
            "skipped": skipped,
            "stats": risk.summary_stats(values),
        }
    )


@api.get("/portfolios/<name>/backtest")
def backtest(name):
    confidence = _confidence()
    try:
        window = int(request.args.get("window", 250))
    except ValueError:
        raise ValueError("window must be an integer")
    loaded = _load(name)
    if loaded is None:
        return jsonify({"error": "portfolio not found"}), 404
    _, _, dates, values = loaded
    result = risk.rolling_backtest(values, confidence, window)
    result["dates"] = dates[window:]
    result["returns"] = values[window:]
    result["confidence"] = confidence
    return jsonify(result)
