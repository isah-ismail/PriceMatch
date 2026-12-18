from sqlalchemy import (
    MetaData, Table, Column, Text,
    Boolean, DateTime, Uuid
)

auth_metadata = MetaData()

users = Table(
    "users",
    auth_metadata,
    Column("id", Uuid, primary_key=True),
    Column("email", Text, nullable=False, unique=True),
    Column("password_hash", Text, nullable=False),
    Column("email_opt_in", Boolean, nullable=False),
    Column("created_at", DateTime(timezone=True)),
    Column("last_login_at", DateTime(timezone=True)),
    Column("is_active", Boolean, nullable=False),
    schema="public"
)

sessions = Table(
    "sessions",
    auth_metadata,
    Column("id", Uuid, primary_key=True),
    Column("user_id", Uuid, nullable=False),
    Column("token_hash", Text, nullable=False, unique=True),
    Column("created_at", DateTime(timezone=True)),
    Column("expires_at", DateTime(timezone=True)),
    Column("revoked_at", DateTime(timezone=True)),
    schema="public"
)
