import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.main import app
from app.db.base import Base
from app.db.session import get_db

TEST_DB_URL = "sqlite:///./test.db"

engine = create_engine(TEST_DB_URL, connect_args={"check_same_thread": False})
TestingSession = sessionmaker(autocommit=False, autoflush=False, bind=engine)


def override_get_db():
    db = TestingSession()
    try:
        yield db
    finally:
        db.close()


@pytest.fixture(autouse=True)
def setup_db():
    Base.metadata.create_all(bind=engine)
    yield
    Base.metadata.drop_all(bind=engine)


@pytest.fixture
def client():
    app.dependency_overrides[get_db] = override_get_db
    with TestClient(app) as c:
        yield c
    app.dependency_overrides.clear()


# ──────────────────────────────────────────────────────────
# Helpers
# ──────────────────────────────────────────────────────────

WS = "ws_1"
USER = "usr_1"
ALL_PERMS = "approval:read,approval:create,approval:decide,approval:cancel"

HEADERS = {
    "X-User-Id": USER,
    "X-Workspace-Id": WS,
    "X-Permissions": ALL_PERMS,
}


def create_request(client, *, workspace_id=WS, extra_headers=None, **kwargs):
    body = {
        "source_type": "publication",
        "source_id": "pub_123",
        "title": "Test request",
        "reviewer_user_ids": ["usr_2"],
        **kwargs,
    }
    headers = {**HEADERS, "X-Workspace-Id": workspace_id}
    if extra_headers:
        headers.update(extra_headers)
    return client.post(
        f"/api/v1/workspaces/{workspace_id}/approval-requests",
        json=body,
        headers=headers,
    )
