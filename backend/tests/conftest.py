from collections.abc import Iterator
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from backend.migrations.runner import upgrade_database
from backend.server import create_app


@pytest.fixture
def database_url(tmp_path: Path) -> str:
    # Each test gets an independent migrated database so tests never leak
    # counters or schema state into one another.
    url = f"sqlite:///{tmp_path / 'database.db'}"
    upgrade_database(url)
    return url


@pytest.fixture
def client(database_url: str) -> Iterator[TestClient]:
    # Entering the context manager runs FastAPI's lifespan so the SQLAlchemy
    # engine is initialized before requests and disposed after each test.
    with TestClient(create_app(database_url)) as test_client:
        yield test_client
