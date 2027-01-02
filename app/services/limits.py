import os
from collections import deque
from threading import Lock
from time import monotonic

from fastapi import Depends, HTTPException, Request

MINUTE = 60
HOUR = 60 * MINUTE
DAY = 24 * HOUR
MAX_KEYS = 10_000


class RateLimit:
    """Allows a number of requests per key within a time window.

    Counts are kept in memory, so they start again when the server restarts.
    """

    def __init__(self, times: int, seconds: int, message: str):
        self.times = times
        self.seconds = seconds
        self.message = message
        self.requests: dict[str, deque[float]] = {}
        self.lock = Lock()

    def check(self, key: str) -> None:
        now = monotonic()
        oldest_allowed = now - self.seconds
        with self.lock:
            if len(self.requests) >= MAX_KEYS:
                self.remove_old(oldest_allowed)
            times = self.requests.setdefault(key, deque())
            while times and times[0] <= oldest_allowed:
                times.popleft()
            if len(times) >= self.times:
                wait = int(times[0] - oldest_allowed) + 1
                raise HTTPException(
                    status_code=429,
                    detail=self.message,
                    headers={"Retry-After": str(wait)},
                )
            times.append(now)

    def remove_old(self, oldest_allowed: float) -> None:
        self.requests = {
            key: times
            for key, times in self.requests.items()
            if times and times[-1] > oldest_allowed
        }


TRY_LATER = "Too many attempts. Please try again later."
signup_limit = RateLimit(5, HOUR, TRY_LATER)
login_limit = RateLimit(10, 15 * MINUTE, TRY_LATER)
verify_limit = RateLimit(20, 15 * MINUTE, TRY_LATER)
resend_limit = RateLimit(10, HOUR, TRY_LATER)

ask_minute_limit = RateLimit(
    10, MINUTE, "You are asking very quickly. Please wait a minute."
)
ask_day_limit = RateLimit(
    40, DAY, "You have reached today's question limit. Please come back tomorrow."
)
# Protects the free Gemini and Tavily limits, which all users share
ask_total_limit = RateLimit(
    200, DAY, "GAMEX has reached today's question limit. Please come back tomorrow."
)


def client_ip(request: Request) -> str:
    # On Render every request comes through its proxy, which sets this header.
    # Anywhere else a user could fake it, so it is ignored.
    if os.getenv("RENDER"):
        ip = request.headers.get("cf-connecting-ip")
        if ip:
            return ip
    return request.client.host if request.client else "unknown"


def limit_by_ip(limit: RateLimit):
    def check(request: Request) -> None:
        limit.check(client_ip(request))

    return Depends(check)


def check_question_limits(user_id: int) -> None:
    ask_minute_limit.check(str(user_id))
    ask_day_limit.check(str(user_id))
    ask_total_limit.check("everyone")