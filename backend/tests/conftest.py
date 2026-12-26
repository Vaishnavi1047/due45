"""Tests use their own throw-away database, never your real one."""
import os
import tempfile

os.environ["DUES45_STORAGE"] = tempfile.mkdtemp()
os.environ.pop("DATABASE_URL", None)
os.environ["DEMO_MODE"] = "1"

import pytest
from fastapi.testclient import TestClient


@pytest.fixture(scope="session")
def client():
    from app.main import app
    with TestClient(app) as c:      # starting the app builds the demo world once
        yield c
