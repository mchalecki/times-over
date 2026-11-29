from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from times_over.config import AppConfig
from times_over.main import create_app


@pytest.fixture()
def db_path(tmp_path: Path) -> str:
    return str(tmp_path / "test-times-over.db")


@pytest.fixture()
def client(db_path: str):
    app = create_app(AppConfig(database_path=db_path, sse_heartbeat_seconds=1.0))
    with TestClient(app) as test_client:
        yield test_client


def auth_headers(token: str) -> dict[str, str]:
    return {"X-Player-Token": token}
