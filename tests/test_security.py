import pytest

pytest.importorskip("argon2")
pytest.importorskip("jwt")

from app.core.ratelimit import SlidingWindowLimiter  # noqa: E402
from app.core.security import (  # noqa: E402
    create_access_token,
    create_refresh_token,
    decode_token,
    hash_password,
    verify_password,
)


def test_password_hashing():
    h = hash_password("CorrectHorse1")
    assert h != "CorrectHorse1" and h.startswith("$argon2")
    assert verify_password("CorrectHorse1", h)
    assert not verify_password("wrong", h)


def test_token_types_are_not_interchangeable():
    access = create_access_token(5, "user")
    refresh = create_refresh_token(5)
    assert decode_token(access, "access")["sub"] == "5"
    assert decode_token(access, "refresh") is None
    assert decode_token(refresh, "access") is None
    assert decode_token("garbage", "access") is None


def test_rate_limiter():
    rl = SlidingWindowLimiter(2, 60)
    assert rl.allow("a") and rl.allow("a") and not rl.allow("a")
    assert rl.allow("b")
