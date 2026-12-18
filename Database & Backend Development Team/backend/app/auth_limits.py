from collections import OrderedDict
from threading import Lock
from time import monotonic
from hashlib import sha256

from .errors import ApiError


class RateLimiter:
    def __init__(self, window=300, capacity=20000):
        self.window = window
        self.capacity = capacity
        self.entries = OrderedDict()
        self.lock = Lock()

    def check(self, limits):
        now = monotonic()

        with self.lock:
            while self.entries:
                key, (started, count) = next(
                    iter(self.entries.items())
                )

                if now - started < self.window:
                    break

                self.entries.popitem(last=False)

            def reject():
                raise ApiError(
                    "Too many attempts. Try again later.",
                    status_code=429,
                    code="too_many_requests"
                )

            new_keys = sum(
                key not in self.entries
                for key, maximum in limits
            )

            if len(self.entries) + new_keys > self.capacity:
                reject()

            for key, maximum in limits:
                _, count = self.entries.get(
                    key, (now, 0)
                )
                if count >= maximum:
                    reject()

            for key, maximum in limits:
                started, count = self.entries.get(
                    key, (now, 0)
                )
                self.entries[key] = (started, count + 1)


auth_rate_limiter = RateLimiter()


def check_auth_rate(request, action, email):
    ip = request.client.host if request.client else "unknown"

    identity = sha256(
        email.strip().lower().encode()
    ).hexdigest()

    auth_rate_limiter.check([
        ((action, "ip", ip), 50),
        ((action, "account", identity), 10)
    ])
