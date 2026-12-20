import os


class Config:
    """Application settings. Set DATABASE_URL to use PostgreSQL.

    Example: postgresql+psycopg2://user:password@localhost:5432/risk
    Without it, the app falls back to a local SQLite file so it runs out of the box.
    """

    DATABASE_URL = os.environ.get("DATABASE_URL", "sqlite:///risk.db")
    # Path to a prices CSV (for example from Kaggle). Leave empty to use simulated data.
    PRICES_CSV = os.environ.get("PRICES_CSV", "")
    # Set RESEED=1 to replace the stored portfolios when you change the data source.
    RESEED = os.environ.get("RESEED", "0") == "1"
    SEED_ON_START = os.environ.get("SEED_ON_START", "1") == "1"
    CORS_ORIGINS = os.environ.get("CORS_ORIGINS", "*")
