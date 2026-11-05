import os
from uuid import uuid4

# Do not load a developer's real JWT secret into the test suite.
os.environ["JWT_SECRET_KEY"] = "assessment-tests-only-secret-at-least-32-characters"

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, event, text
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from app.db.base import Base
from app.db.session import get_db, engine as application_engine
from app.main import app
from app.seed import seed_assessment


@pytest.fixture
def db_engine():
    """SQLite by default; TEST_POSTGRES=1 uses a disposable PostgreSQL schema.

    PostgreSQL tests use the existing .env connection, never drop existing tables,
    and apply the actual Alembic migrations inside a uniquely named test schema.
    """
    if os.getenv("TEST_POSTGRES") == "1":
        from alembic import command
        from alembic.config import Config
        import app.db.session as session_module

        schema = f"test_assessment_{uuid4().hex}"
        with application_engine.begin() as connection:
            connection.execute(text(f'CREATE SCHEMA "{schema}"'))
        engine = create_engine(application_engine.url, connect_args={"options": f"-csearch_path={schema}"})
        previous = session_module.engine
        try:
            session_module.engine = engine
            command.upgrade(Config("alembic.ini"), "head")
        finally:
            session_module.engine = previous
        try:
            yield engine
        finally:
            engine.dispose()
            with application_engine.begin() as connection:
                connection.execute(text(f'DROP SCHEMA "{schema}" CASCADE'))
    else:
        engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
        @event.listens_for(engine, "connect")
        def foreign_keys(connection, record):
            connection.execute("PRAGMA foreign_keys=ON")
        Base.metadata.create_all(engine)
        yield engine
        engine.dispose()


@pytest.fixture
def seeded(db_engine):
    with Session(db_engine) as db, db.begin():
        seed_assessment(db)
    return db_engine


@pytest.fixture
def client(seeded):
    def override_db():
        with Session(seeded, autoflush=False) as db:
            yield db
    app.dependency_overrides[get_db] = override_db
    with TestClient(app) as client:
        yield client
    app.dependency_overrides.clear()


def register_and_login(client, email="ana@example.com"):
    payload = {"name": "Ana", "email": email, "password": "test-password"}
    response = client.post("/auth/register", json=payload)
    assert response.status_code == 201, response.text
    assert "password" not in response.json() and "password_hash" not in response.json()
    response = client.post("/auth/login", json={"email": email, "password": payload["password"]})
    assert response.status_code == 200
    return {"Authorization": f"Bearer {response.json()['access_token']}"}


@pytest.fixture
def auth(client):
    return register_and_login(client)
