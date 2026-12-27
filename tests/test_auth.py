import jwt
import pytest

from backend.auth import (
    hash_password,
    verify_password,
    create_access_token,
    SECRET_KEY,
    ALGORITHM
)


def test_password_hashing():
    password = "testpassword123"
    hashed = hash_password(password)

    assert hashed != password
    assert verify_password(password, hashed)


def test_wrong_password():
    hashed = hash_password("testpassword123")
    assert not verify_password("wrongpassword", hashed)


def test_unique_password_hashes():
    password = "testpassword123"
    assert hash_password(password) != hash_password(password)


def test_access_token():
    token = create_access_token(42)

    payload = jwt.decode(
        token,
        SECRET_KEY,
        algorithms=[ALGORITHM],
        issuer="taskflow",
        audience="taskflow-api"
    )

    assert payload["sub"] == "42"
    assert payload["exp"] > payload["iat"]


def test_invalid_token():
    with pytest.raises(jwt.InvalidTokenError):
        jwt.decode(
            "invalidtoken",
            SECRET_KEY,
            algorithms=[ALGORITHM]
        )
