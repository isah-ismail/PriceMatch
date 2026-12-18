from sqlalchemy import (
    MetaData, Table, Column,
    Text, Uuid, DateTime
)

google_metadata = MetaData()

google_identities = Table(
    "google_identities",
    google_metadata,
    Column("google_subject", Text, primary_key=True),
    Column("user_id", Uuid, nullable=False, unique=True),
    Column("created_at", DateTime(timezone=True)),
    schema="pricematch"
)

google_challenges = Table(
    "google_login_challenges",
    google_metadata,
    Column("challenge_hash", Text, primary_key=True),
    Column("nonce_hash", Text, nullable=False),
    Column("origin", Text, nullable=False),
    Column("expires_at", DateTime(timezone=True), nullable=False),
    schema="pricematch"
)
