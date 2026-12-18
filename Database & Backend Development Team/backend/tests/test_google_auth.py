from datetime import timedelta

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, select, update
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from app.main import create_app
from app.database import get_db
from app.auth_tables import auth_metadata, users, sessions
from app.google_auth_tables import (
    google_metadata,
    google_identities,
    google_challenges
)
from app.services import auth, google_auth
from app.auth_limits import RateLimiter
import app.auth_limits as limits

BASE = "/api/v1/auth"
ORIGIN = "http://localhost:8001"
CLIENT_ID = "test.apps.googleusercontent.com"


@pytest.fixture
def google_client(monkeypatch):

    monkeypatch.setenv("PRICEMATCH_AUTH_ENABLED", "1")
    monkeypatch.setenv("PRICEMATCH_REGISTRATION_ENABLED", "1")
    monkeypatch.setenv("PRICEMATCH_GOOGLE_AUTH_ENABLED", "1")
    monkeypatch.setenv("GOOGLE_CLIENT_ID", CLIENT_ID)
    monkeypatch.setenv("PRICEMATCH_GOOGLE_ORIGINS", ORIGIN)

    monkeypatch.setattr(
        limits, "auth_rate_limiter", RateLimiter()
    )

    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
        hide_parameters=True
    ).execution_options(
        schema_translate_map={
            "public": None,
            "pricematch": None
        }
    )

    auth_metadata.create_all(engine)
    google_metadata.create_all(engine)

    claims = {}

    def fake_verify(token, request, audience):
        assert audience == CLIENT_ID
        return dict(claims)

    monkeypatch.setattr(
        google_auth.id_token,
        "verify_oauth2_token",
        fake_verify
    )

    app = create_app()

    def test_db():
        with Session(engine) as db:
            yield db

    app.dependency_overrides[get_db] = test_db

    with TestClient(
        app,
        base_url="https://testserver",
        headers={"Origin": ORIGIN}
    ) as client:
        yield client, engine, claims

    engine.dispose()


def prepare(client, claims):

    response = client.post(BASE + "/google/challenge")
    assert response.status_code == 200, response.text

    challenge = response.json()

    claims.update({
        "sub": "google-test-user-1",
        "email": "testuser@gmail.com",
        "email_verified": True,
        "nonce": challenge["nonce"]
    })

    return {
        "credential": "test-only-google-token",
        "challenge": challenge["challenge"]
    }


def test_google_registration(google_client):

    client, engine, claims = google_client

    body = prepare(client, claims)

    response = client.post(BASE + "/google", json=body)

    assert response.status_code == 200, response.text

    token = response.json()["access_token"]

    result = client.get(
        BASE + "/me",
        headers={"Authorization": "Bearer " + token}
    )

    assert result.status_code == 200
    assert result.json()["email"] == "testuser@gmail.com"

    with Session(engine) as db:
        assert len(db.execute(select(users)).all()) == 1
        assert len(db.execute(select(google_identities)).all()) == 1
        assert len(db.execute(select(sessions)).all()) == 1


def test_returning_google_user(google_client):

    client, engine, claims = google_client

    for _ in range(2):
        body = prepare(client, claims)
        assert client.post(
            BASE + "/google", json=body
        ).status_code == 200

    with Session(engine) as db:
        assert len(db.execute(select(users)).all()) == 1
        assert len(db.execute(select(sessions)).all()) == 2


def test_google_replay_rejected(google_client):

    client, engine, claims = google_client

    body = prepare(client, claims)

    assert client.post(
        BASE + "/google", json=body
    ).status_code == 200

    assert client.post(
        BASE + "/google", json=body
    ).status_code == 401


def test_wrong_nonce(google_client):

    client, engine, claims = google_client

    body = prepare(client, claims)

    claims["nonce"] = "x" * 43

    assert client.post(
        BASE + "/google", json=body
    ).status_code == 401


def test_expired_challenge(google_client):

    client, engine, claims = google_client

    body = prepare(client, claims)

    with Session(engine) as db:
        db.execute(update(google_challenges).values(
            expires_at=auth.utcnow() - timedelta(minutes=1)
        ))
        db.commit()

    assert client.post(
        BASE + "/google", json=body
    ).status_code == 401


def test_unverified_email(google_client):

    client, engine, claims = google_client

    body = prepare(client, claims)

    claims["email_verified"] = False

    assert client.post(
        BASE + "/google", json=body
    ).status_code == 401


def test_untrusted_origin(google_client):

    client, engine, claims = google_client

    response = client.post(
        BASE + "/google/challenge",
        headers={"Origin": "https://untrusted.example"}
    )

    assert response.status_code == 403


def test_http_rejected(google_client):

    client, engine, claims = google_client

    response = client.post(
        "http://testserver" + BASE + "/google/challenge"
    )

    assert response.status_code == 403


def test_existing_password_account_not_linked(google_client):

    client, engine, claims = google_client

    response = client.post(
        BASE + "/register",
        json={
            "email": "testuser@gmail.com",
            "password": "Test-only-long-password-2026!"
        }
    )

    assert response.status_code == 202

    body = prepare(client, claims)

    assert client.post(
        BASE + "/google", json=body
    ).status_code == 409

    with Session(engine) as db:
        assert len(db.execute(select(google_identities)).all()) == 0


def test_google_disabled(google_client, monkeypatch):

    client, engine, claims = google_client

    monkeypatch.setenv(
        "PRICEMATCH_GOOGLE_AUTH_ENABLED", "0"
    )

    assert client.post(
        BASE + "/google/challenge"
    ).status_code == 503


def test_wrong_google_token(google_client, monkeypatch):

    client, engine, claims = google_client

    body = prepare(client, claims)

    def invalid_token(*args, **kwargs):
        raise ValueError("Invalid test token")

    monkeypatch.setattr(
        google_auth.id_token,
        "verify_oauth2_token",
        invalid_token
    )

    assert client.post(
        BASE + "/google", json=body
    ).status_code == 401
