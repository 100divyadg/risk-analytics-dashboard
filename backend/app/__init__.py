from flask import Flask
from flask_cors import CORS
from sqlalchemy.pool import StaticPool

from .config import Config
from .db import init_db, make_engine
from .routes import api
from .seed import seed_if_empty


def create_app(config: dict | None = None) -> Flask:
    app = Flask(__name__)
    app.config.from_object(Config)
    if config:
        app.config.update(config)

    engine = make_engine(app.config["DATABASE_URL"])
    init_db(engine)
    app.extensions["engine"] = engine
    if app.config["SEED_ON_START"]:
        seed_if_empty(
            engine,
            prices_csv=app.config["PRICES_CSV"] or None,
            force=app.config["RESEED"],
        )
    # Gunicorn runs with --preload, so the app (and the seeding above) is created once
    # in the master process and then forked. Drop pooled connections so workers do not
    # share a database socket with the master. An in-memory SQLite database lives in its
    # single connection, so it is kept.
    if not isinstance(engine.pool, StaticPool):
        engine.dispose()

    CORS(app, resources={r"/api/*": {"origins": app.config["CORS_ORIGINS"]}})
    app.register_blueprint(api)
    return app
