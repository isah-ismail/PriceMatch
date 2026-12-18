from pydantic import BaseModel, Field, SecretStr


class GoogleChallengeOut(BaseModel):
    client_id: str
    nonce: str
    challenge: str
    expires_in: int = 300


class GoogleLoginIn(BaseModel):
    credential: SecretStr = Field(
        min_length=1,
        max_length=16384
    )

    challenge: SecretStr = Field(
        min_length=43,
        max_length=43
    )
