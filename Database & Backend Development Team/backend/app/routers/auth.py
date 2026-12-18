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
