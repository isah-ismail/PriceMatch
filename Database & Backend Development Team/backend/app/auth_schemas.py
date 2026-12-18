from datetime import datetime
from uuid import UUID

from pydantic import (
    BaseModel, EmailStr, Field, SecretStr
)


class RegisterIn(BaseModel):
    email: EmailStr
    password: SecretStr = Field(
        min_length=15, max_length=128
    )
    email_opt_in: bool = False


class LoginIn(BaseModel):
    email: EmailStr
    password: SecretStr = Field(
        min_length=1, max_length=128
    )


class UserOut(BaseModel):
    id: UUID
    email: EmailStr


class TokenOut(BaseModel):
    access_token: str
    token_type: str = "bearer"
    expires_at: datetime
    user: UserOut
