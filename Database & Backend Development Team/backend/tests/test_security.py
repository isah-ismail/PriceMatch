from app.security import (
    hash_password,
    verify_password,
    generate_session_token,
    hash_session_token,
)


def test_password_hashing():
    password = "Test-only-password-2026!"
    encoded = hash_password(password)

    assert encoded != password
    assert encoded.startswith("$argon2id$")
    assert verify_password(password, encoded)
    assert not verify_password("wrong-password", encoded)


def test_unique_password_salts():
    password = "Test-only-password-2026!"
    assert hash_password(password) != hash_password(password)


def test_invalid_password_hash():
    assert not verify_password("password", "invalid-hash")


def test_session_tokens():
    first = generate_session_token()
    second = generate_session_token()

    assert first != second
    assert len(first) >= 43
    assert len(hash_session_token(first)) == 64
    assert hash_session_token(first) == hash_session_token(first)
    assert hash_session_token(first) != hash_session_token(second)
