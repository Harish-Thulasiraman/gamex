import os

# Set before the app is imported, so tests never use the keys or database in .env
SERVER = "postgresql+psycopg://gamex:local-only@127.0.0.1:5434"
os.environ.update(
    DATABASE_URL=f"{SERVER}/gamex_test",
    SECRET_KEY="only-for-tests-" * 4,
    COOKIE_SECURE="false",
    BREVO_API_KEY="",
    EMAIL_FROM="",
    GEMINI_API_KEY="fake",
    TAVILY_API_KEY="fake",
)

import pytest
from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, text

from app.database import engine
from app.main import app
from app.routers import auth
from app.services import answer, limits

PASSWORD = "good-password-1"


@pytest.fixture(scope="session", autouse=True)
def test_database():
    """Makes a new, empty gamex_test database using the real migrations."""
    server = create_engine(f"{SERVER}/postgres", isolation_level="AUTOCOMMIT")
    with server.connect() as conn:
        conn.execute(text("DROP DATABASE IF EXISTS gamex_test WITH (FORCE)"))
        conn.execute(text("CREATE DATABASE gamex_test"))
    server.dispose()
    command.upgrade(Config("alembic.ini"), "head")
    yield
    engine.dispose()


@pytest.fixture(autouse=True)
def empty_tables(test_database):
    with engine.begin() as conn:
        conn.execute(text("TRUNCATE users, knowledge_chunks RESTART IDENTITY CASCADE"))


@pytest.fixture(autouse=True)
def emails(monkeypatch):
    """Collects (email, code) pairs instead of sending real emails."""
    sent = []
    monkeypatch.setattr(auth, "send_code", lambda email, code: sent.append((email, code)))
    return sent


@pytest.fixture(autouse=True)
def model(monkeypatch):
    """Replaces Gemini. Tests set model.replies and read model.calls."""

    class FakeModel:
        def __init__(self):
            self.replies = ["A short answer."]
            self.calls = []

        def stream(self, history, question, sections, can_search):
            self.calls.append((question, sections, can_search))
            yield self.replies[min(len(self.calls), len(self.replies)) - 1]

    fake = FakeModel()
    monkeypatch.setattr(answer, "stream_answer", fake.stream)
    monkeypatch.setattr(answer, "search_knowledge", lambda question, previous="": [])
    return fake

@pytest.fixture(autouse=True)
def fresh_limits():
    for item in vars(limits).values():
        if isinstance(item, limits.RateLimit):
            item.requests.clear()

            
@pytest.fixture
def client():
    return TestClient(app)


@pytest.fixture
def login(emails):
    """login("a@example.com") returns a client that is signed in as that user."""

    def sign_in(email):
        user = TestClient(app)
        details = {"email": email, "password": PASSWORD}
        assert user.post("/auth/signup", json=details).status_code == 201
        code = emails[-1][1]
        response = user.post("/auth/verify", json={"email": email, "code": code})
        assert response.status_code == 200
        return user

    return sign_in