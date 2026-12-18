from datetime import datetime, timedelta, timezone
from uuid import uuid4
from threading import BoundedSemaphore

from sqlalchemy import select, insert, update, func
from sqlalchemy.exc import IntegrityError

from ..auth_tables import users, sessions
from ..security import (
    hash_password,
    verify_password,
    generate_session_token,
    hash_session_token
)
from ..errors import ApiError

HASH_SLOTS = BoundedSemaphore(2)
DUMMY_HASH = hash_password(generate_session_token())


def utcnow():
    return datetime.now(timezone.utc)


def session_hash(token):
    return hash_session_token("pricematch:" + token)


def invalid_credentials():
    return ApiError(
        "Invalid credentials",
        status_code=401,
        code="unauthorized"
    )


def limited_hash(function, *args):
    if not HASH_SLOTS.acquire(blocking=False):
        raise ApiError(
            "Please try again shortly",
            status_code=429,
            code="too_many_requests"
        )
    try:
        return function(*args)
    finally:
        HASH_SLOTS.release()


def register(db, body):
    email = str(body.email).strip().lower()
    encoded = limited_hash(
        hash_password,
        body.password.get_secret_value()
    )

    try:
        db.execute(insert(users).values(
            id=uuid4(),
            email=email,
            password_hash=encoded,
            email_opt_in=body.email_opt_in,
            created_at=utcnow(),
            is_active=True
        ))
        db.commit()

    except IntegrityError:
        db.rollback()

        existing = db.execute(
            select(users.c.id)
            .where(func.lower(users.c.email) == email)
        ).first()

        if existing is None:
            raise

    return {
        "message": "Registration request processed. You can try signing in."
    }


def login(db, body):
    email = str(body.email).strip().lower()

    user = db.execute(
        select(users).where(func.lower(users.c.email) == email)
    ).mappings().first()

    encoded = (
        user["password_hash"] if user else DUMMY_HASH
    )

    valid = limited_hash(
        verify_password,
        body.password.get_secret_value(),
        encoded
    )

    if not user or not valid or not user["is_active"]:
        raise invalid_credentials()

    return issue_session(db, user)


def issue_session(db, user):
    now = utcnow()
    expires = now + timedelta(hours=24)
    token = "pm_" + generate_session_token()

    db.execute(insert(sessions).values(
        id=uuid4(),
        user_id=user["id"],
        token_hash=session_hash(token),
        created_at=now,
        expires_at=expires
    ))

    db.execute(
        update(users)
        .where(users.c.id == user["id"])
        .values(last_login_at=now)
    )

    db.commit()

    return {
        "access_token": token,
        "token_type": "bearer",
        "expires_at": expires,
        "user": {
            "id": user["id"],
            "email": user["email"]
        }
    }


def current_user(db, token):
    if len(token) != 46 or not token.startswith("pm_"):
        raise invalid_credentials()

    user = db.execute(
        select(users.c.id, users.c.email)
        .select_from(
            users.join(
                sessions,
                users.c.id == sessions.c.user_id
            )
        )
        .where(
            sessions.c.token_hash == session_hash(token),
            sessions.c.revoked_at.is_(None),
            sessions.c.expires_at > utcnow(),
            users.c.is_active.is_(True)
        )
    ).mappings().first()

    if user is None:
        raise invalid_credentials()

    return dict(user)


def logout(db, token):
    current_user(db, token)

    db.execute(
        update(sessions)
        .where(
            sessions.c.token_hash == session_hash(token),
            sessions.c.revoked_at.is_(None)
        )
        .values(revoked_at=utcnow())
    )

    db.commit()
