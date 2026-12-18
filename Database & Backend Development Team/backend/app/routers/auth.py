import os

from fastapi import (
    APIRouter, Depends, Request, Response
)
from fastapi.security import (
    HTTPBearer, HTTPAuthorizationCredentials
)
from sqlalchemy.orm import Session
from sqlalchemy.exc import SQLAlchemyError

from ..database import get_db
from ..auth_limits import check_auth_rate
from ..auth_schemas import (
    RegisterIn, LoginIn, UserOut, TokenOut
)
from ..services import auth as svc
from ..errors import ApiError, ServiceUnavailableError

router = APIRouter(prefix="/auth", tags=["auth"])
bearer = HTTPBearer(auto_error=False)



def call_auth(db, operation, *args):
    try:
        return operation(db, *args)
    except SQLAlchemyError:
        try:
            db.rollback()
        except SQLAlchemyError:
            pass

        raise ServiceUnavailableError(
            "Authentication service temporarily unavailable"
        ) from None


def require_transport(request: Request):
    if os.getenv("PRICEMATCH_AUTH_ENABLED") != "1":
        raise ApiError(
            "Authentication is not enabled",
            status_code=503,
            code="service_unavailable"
        )

    if request.url.scheme != "https":
        raise ApiError(
            "HTTPS is required",
            status_code=403,
            code="forbidden"
        )


def get_token(
    credentials: HTTPAuthorizationCredentials = Depends(bearer)
):
    if credentials is None:
        raise svc.invalid_credentials()
    return credentials.credentials


def require_user(
    token: str = Depends(get_token),
    db: Session = Depends(get_db),
    _: None = Depends(require_transport)
):
    return call_auth(db, svc.current_user, token)


@router.post("/register", status_code=202)
def register(
    body: RegisterIn,
    request: Request,
    response: Response,
    db: Session = Depends(get_db),
    _: None = Depends(require_transport)
):
    response.headers["Cache-Control"] = "no-store"

    if os.getenv("PRICEMATCH_REGISTRATION_ENABLED") != "1":
        raise ApiError(
            "Registration is not enabled",
            status_code=503,
            code="service_unavailable"
        )
    check_auth_rate(request, "register", str(body.email))
    return call_auth(db, svc.register, body)


@router.post("/login", response_model=TokenOut)
def login(
    body: LoginIn,
    request: Request,
    response: Response,
    db: Session = Depends(get_db),
    _: None = Depends(require_transport)
):
    response.headers["Cache-Control"] = "no-store"
    check_auth_rate(request, "login", str(body.email))
    return call_auth(db, svc.login, body)


@router.get("/me", response_model=UserOut)
def me(
    response: Response,
    user: dict = Depends(require_user)
):
    response.headers["Cache-Control"] = "no-store"
    return user


@router.post("/logout", status_code=204)
def logout(
    token: str = Depends(get_token),
    db: Session = Depends(get_db),
    _: None = Depends(require_transport)
):
    call_auth(db, svc.logout, token)
    return Response(
        status_code=204,
        headers={"Cache-Control": "no-store"}
    )


def require_owner(actor: dict, requested_id):
    if actor["id"] != requested_id:
        raise ApiError(
            "Access denied",
            status_code=403,
            code="forbidden"
        )

    return actor["id"]


from .. import auth_limits as google_limits
from ..services import google_auth as google_svc
from ..google_auth_schemas import (
    GoogleChallengeOut,
    GoogleLoginIn
)


def require_google(
    request: Request,
    _: None = Depends(require_transport)
):
    if os.getenv("PRICEMATCH_GOOGLE_AUTH_ENABLED") != "1":
        raise ServiceUnavailableError(
            "Google authentication is not enabled"
        )

    client_id = os.getenv("GOOGLE_CLIENT_ID", "").strip()

    if not client_id.endswith(".apps.googleusercontent.com"):
        raise ServiceUnavailableError(
            "Google authentication is not configured"
        )

    allowed = {
        origin.strip()
        for origin in os.getenv(
            "PRICEMATCH_GOOGLE_ORIGINS", ""
        ).split(",")
        if origin.strip()
    }

    origin = request.headers.get("Origin", "")

    if not origin or origin not in allowed:
        raise ApiError(
            "Origin not allowed",
            status_code=403,
            code="forbidden"
        )

    return client_id, origin


def check_google_rate(request, action):

    ip = request.client.host if request.client else "unknown"

    google_limits.auth_rate_limiter.check([
        ((action, "ip", ip), 30),
        ((action, "global"), 1000)
    ])


@router.post(
    "/google/challenge",
    response_model=GoogleChallengeOut
)
def google_challenge(
    request: Request,
    response: Response,
    db: Session = Depends(get_db),
    config: tuple = Depends(require_google)
):
    response.headers["Cache-Control"] = "no-store"

    check_google_rate(request, "google_challenge")

    client_id, origin = config

    return call_auth(
        db,
        google_svc.create_challenge,
        client_id,
        origin
    )


@router.post("/google", response_model=TokenOut)
def google_login(
    body: GoogleLoginIn,
    request: Request,
    response: Response,
    db: Session = Depends(get_db),
    config: tuple = Depends(require_google)
):
    response.headers["Cache-Control"] = "no-store"

    check_google_rate(request, "google_login")

    client_id, origin = config

    return call_auth(
        db,
        google_svc.login,
        body,
        client_id,
        origin
    )
