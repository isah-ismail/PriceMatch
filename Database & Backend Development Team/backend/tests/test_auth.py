import pytest

from datetime import timedelta
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, select, update
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from app.main import create_app
from app.database import get_db
from app.auth_tables import auth_metadata, users, sessions
from app.services.auth import utcnow, session_hash
from app.auth_limits import RateLimiter
import app.auth_limits as limits

BASE = "/api/v1/auth"

ACCOUNT = {
    "email": "fatima-test@example.com",
    "password": "Test-only-long-password-2026!"
}


@pytest.fixture
def auth_client(monkeypatch):
    monkeypatch.setenv("PRICEMATCH_AUTH_ENABLED", "1")
    monkeypatch.setenv("PRICEMATCH_REGISTRATION_ENABLED", "1")
    monkeypatch.setattr(limits, "auth_rate_limiter", RateLimiter())

    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
        hide_parameters=True
    ).execution_options(
        schema_translate_map={"public": None}
    )

    auth_metadata.create_all(engine)

    app = create_app()

    def test_db():
        with Session(engine) as db:
            yield db

    app.dependency_overrides[get_db] = test_db

    with TestClient(
        app, base_url="https://testserver"
    ) as client:
        yield client, engine

    engine.dispose()


def create_account(client):
    response = client.post(
        BASE + "/register", json=ACCOUNT
    )
    assert response.status_code == 202, response.text


def login(client):
    response = client.post(
        BASE + "/login", json=ACCOUNT
    )
    assert response.status_code == 200, response.text
    return response.json()


def test_registration_and_password_storage(auth_client):
    client, engine = auth_client

    create_account(client)

    with Session(engine) as db:
        row = db.execute(
            select(users)
        ).mappings().one()

        assert row["email"] == ACCOUNT["email"]
        assert row["password_hash"] != ACCOUNT["password"]
        assert row["password_hash"].startswith("$argon2id$")


def test_duplicate_registration(auth_client):
    client, engine = auth_client

    create_account(client)

    response = client.post(
        BASE + "/register",
        json={
            "email": ACCOUNT["email"].upper(),
            "password": "Another-long-password-2026"
        }
    )

    assert response.status_code == 202
    login(client)

    with Session(engine) as db:
        assert len(db.execute(select(users)).all()) == 1


def test_login_and_session_storage(auth_client):
    client, engine = auth_client

    create_account(client)
    result = login(client)

    token = result["access_token"]

    assert token.startswith("pm_")
    assert len(token) == 46
    assert "password_hash" not in result["user"]

    with Session(engine) as db:
        row = db.execute(
            select(sessions)
        ).mappings().one()

        assert row["token_hash"] != token
        assert row["token_hash"] == session_hash(token)


def test_wrong_password(auth_client):
    client, engine = auth_client

    create_account(client)

    response = client.post(
        BASE + "/login",
        json={
            "email": ACCOUNT["email"],
            "password": "wrong-password"
        }
    )

    assert response.status_code == 401


def test_me_and_logout(auth_client):
    client, engine = auth_client

    create_account(client)
    result = login(client)

    headers = {
        "Authorization":
            "Bearer " + result["access_token"]
    }

    response = client.get(
        BASE + "/me", headers=headers
    )

    assert response.status_code == 200
    assert response.json()["email"] == ACCOUNT["email"]

    response = client.post(
        BASE + "/logout", headers=headers
    )

    assert response.status_code == 204

    assert client.get(
        BASE + "/me", headers=headers
    ).status_code == 401


def test_expired_session(auth_client):
    client, engine = auth_client

    create_account(client)
    token = login(client)["access_token"]

    with Session(engine) as db:
        db.execute(update(sessions).values(
            created_at=utcnow() - timedelta(days=2),
            expires_at=utcnow() - timedelta(days=1)
        ))
        db.commit()

    assert client.get(
        BASE + "/me",
        headers={"Authorization": "Bearer " + token}
    ).status_code == 401


def test_inactive_user(auth_client):
    client, engine = auth_client

    create_account(client)
    token = login(client)["access_token"]

    with Session(engine) as db:
        db.execute(update(users).values(
            is_active=False
        ))
        db.commit()

    assert client.get(
        BASE + "/me",
        headers={"Authorization": "Bearer " + token}
    ).status_code == 401

    assert client.post(
        BASE + "/login", json=ACCOUNT
    ).status_code == 401


def test_auth_disabled(auth_client, monkeypatch):
    client, engine = auth_client

    monkeypatch.setenv("PRICEMATCH_AUTH_ENABLED", "0")

    assert client.post(
        BASE + "/login", json=ACCOUNT
    ).status_code == 503


def test_http_rejected(auth_client):
    client, engine = auth_client

    assert client.post(
        "http://testserver" + BASE + "/login",
        json=ACCOUNT
    ).status_code == 403


def test_registration_disabled(auth_client, monkeypatch):
    client, engine = auth_client

    monkeypatch.setenv(
        "PRICEMATCH_REGISTRATION_ENABLED", "0"
    )

    assert client.post(
        BASE + "/register", json=ACCOUNT
    ).status_code == 503


def test_database_error_is_generic(auth_client, monkeypatch):
    from sqlalchemy.exc import SQLAlchemyError
    from app.services import auth as svc

    client, engine = auth_client

    def unavailable(*args):
        raise SQLAlchemyError("TEST_INTERNAL_DETAIL")

    monkeypatch.setattr(svc, "login", unavailable)

    response = client.post(
        BASE + "/login", json=ACCOUNT
    )

    assert response.status_code == 503
    assert "TEST_INTERNAL_DETAIL" not in response.text
