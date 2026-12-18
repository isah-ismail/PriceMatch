import pytest

from app.auth_limits import RateLimiter
from app.errors import ApiError
import app.auth_limits as limits


def test_rate_limit_and_expiry(monkeypatch):
    clock = [0.0]
    monkeypatch.setattr(
        limits, "monotonic", lambda: clock[0]
    )

    limiter = RateLimiter(window=300)
    key = ("login", "account", "test")

    limiter.check([(key, 2)])
    limiter.check([(key, 2)])

    with pytest.raises(ApiError) as exc:
        limiter.check([(key, 2)])

    assert exc.value.status_code == 429

    clock[0] = 301.0
    limiter.check([(key, 2)])


def test_rate_limiter_capacity():
    limiter = RateLimiter(capacity=1)

    limiter.check([("first", 10)])

    with pytest.raises(ApiError) as exc:
        limiter.check([("second", 10)])

    assert exc.value.status_code == 429
