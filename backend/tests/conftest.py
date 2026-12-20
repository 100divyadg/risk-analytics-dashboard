import os
import sys

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))

from app import create_app  # noqa: E402


@pytest.fixture(scope="session")
def client():
    app = create_app({"DATABASE_URL": "sqlite:///:memory:", "TESTING": True})
    return app.test_client()
