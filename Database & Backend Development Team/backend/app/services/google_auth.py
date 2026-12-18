import os
import secrets
from hashlib import sha256
from datetime import timedelta
from functools import partial
from threading import BoundedSemaphore
from uuid import uuid4

import requests
from google.oauth2 import id_token
from google.auth.transport.requests import Request
from google.auth.exceptions import GoogleAuthError, TransportError
from email_validator import validate_email, EmailNotValidError

from sqlalchemy import select, insert, delete, func
from sqlalchemy.exc import IntegrityError

from ..auth_tables import users
from ..google_auth_tables import google_identities, google_challenges
from ..errors import ApiError, ServiceUnavailableError
from ..security import hash_password
from . import auth

VERIFY_SLOTS = BoundedSemaphore(4)


def digest(value):
    return sha256(value.encode("utf-8")).hexdigest()


def conflict():
    return ApiError(
        "Please use your existing sign-in method.",
        status_code=409,
        code="account_conflict"
    )


def create_challenge(db, client_id, origin):
    now = auth.utcnow()

    nonce = secrets.token_urlsafe(32)
    challenge = secrets.token_urlsafe(32)

    db.execute(
        delete(google_challenges).where(
            google_challenges.c.expires_at <= now
        )
    )

    db.execute(insert(google_challenges).values(
        challenge_hash=digest(challenge),
        nonce_hash=digest(nonce),
        origin=origin,
        expires_at=now + timedelta(minutes=5)
    ))

    db.commit()

    return {
        "client_id": client_id,
        "nonce": nonce,
        "challenge": challenge,
        "expires_in": 300
    }


def verify_google_credential(credential, client_id):

    if not VERIFY_SLOTS.acquire(blocking=False):
        raise ApiError(
            "Please try again shortly",
            status_code=429,
            code="too_many_requests"
        )

    try:
        with requests.Session() as http:
            transport = partial(Request(session=http), timeout=5)

            return id_token.verify_oauth2_token(
                credential,
                transport,
                audience=client_id
            )

    except TransportError:
        raise ServiceUnavailableError(
            "Google sign-in temporarily unavailable"
        ) from None

    except (ValueError, GoogleAuthError):
        raise auth.invalid_credentials() from None

    finally:
        VERIFY_SLOTS.release()


def login(db, body, client_id, origin):

    challenge_hash = digest(
        body.challenge.get_secret_value()
    )

    pending = db.execute(
        select(google_challenges).where(
            google_challenges.c.challenge_hash == challenge_hash,
            google_challenges.c.origin == origin,
            google_challenges.c.expires_at > auth.utcnow()
        )
    ).mappings().first()

    if not pending:
        raise auth.invalid_credentials()

    claims = verify_google_credential(
        body.credential.get_secret_value(),
        client_id
    )

    subject = claims.get("sub")
    nonce = claims.get("nonce")
    email = claims.get("email")

    if (
        not isinstance(subject, str)
        or not subject
        or len(subject) > 255
        or not isinstance(nonce, str)
        or len(nonce) != 43
        or not isinstance(email, str)
        or claims.get("email_verified") is not True
    ):
        raise auth.invalid_credentials()

    if claims.get("azp", client_id) != client_id:
        raise auth.invalid_credentials()

    if not secrets.compare_digest(
        digest(nonce), pending["nonce_hash"]
    ):
        raise auth.invalid_credentials()

    try:
        email = validate_email(
            email, check_deliverability=False
        ).normalized.lower()
    except EmailNotValidError:
        raise auth.invalid_credentials() from None

    if not (
        email.endswith("@gmail.com")
        or claims.get("hd")
    ):
        raise auth.invalid_credentials()

    consumed = db.execute(
        delete(google_challenges)
        .where(
            google_challenges.c.challenge_hash == challenge_hash,
            google_challenges.c.nonce_hash == digest(nonce),
            google_challenges.c.origin == origin,
            google_challenges.c.expires_at > auth.utcnow()
        )
        .returning(google_challenges.c.challenge_hash)
    ).first()

    if not consumed:
        raise auth.invalid_credentials()

    user = db.execute(
        select(users)
        .select_from(
            users.join(
                google_identities,
                users.c.id == google_identities.c.user_id
            )
        )
        .where(
            google_identities.c.google_subject == subject
        )
    ).mappings().first()

    if user is not None:
        if not user["is_active"]:
            raise auth.invalid_credentials()

        return auth.issue_session(db, user)

    if os.getenv("PRICEMATCH_REGISTRATION_ENABLED") != "1":
        raise ServiceUnavailableError(
            "Registration is not enabled"
        )

    existing = db.execute(
        select(users.c.id).where(
            func.lower(users.c.email) == email
        )
    ).first()

    if existing:
        raise conflict()

    user_id = uuid4()

    encoded = auth.limited_hash(
        hash_password,
        secrets.token_urlsafe(48)
    )

    try:
        db.execute(insert(users).values(
            id=user_id,
            email=email,
            password_hash=encoded,
            email_opt_in=False,
            created_at=auth.utcnow(),
            is_active=True
        ))

        db.execute(insert(google_identities).values(
            google_subject=subject,
            user_id=user_id,
            created_at=auth.utcnow()
        ))

        return auth.issue_session(db, {
            "id": user_id,
            "email": email
        })

    except IntegrityError:
        db.rollback()
        raise conflict() from None
