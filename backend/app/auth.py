"""
auth.py — demo sign-in with JWT (PRD 10.3 "Auth and permissions").

EXPLAIN (for Q&A):
  - Five seeded demo accounts (owner, CA, two officers, DIC). Passwords are stored only as
    PBKDF2-SHA256 hashes with a per-user salt (Python standard library, 200,000 rounds).
  - POST /auth/login checks the password and returns a signed JWT (HS256) that lasts 8 hours.
    The token carries the user id, role and unit. Every gate re-reads the user from the database
    using the token's user id, so a changed role takes effect at once.
  - The signing key is JWT_SECRET. Locally a development key is used if it is not set; on Vercel
    the API refuses to sign in until JWT_SECRET is set, so a weak key never reaches the internet.
  - Prototype limits, said honestly: shared demo password, no password reset, token kept in the
    browser tab (sessionStorage), no refresh tokens.
"""

import hashlib
import hmac
import os
import secrets
import time

import jwt

ALGO = "HS256"
TTL_S = 8 * 3600
ROUNDS = 200_000
DEMO_PASSWORD = os.environ.get("DEMO_PASSWORD", "dhaaga@2026")


class AuthError(Exception):
    def __init__(self, status: int, msg: str):
        super().__init__(msg)
        self.status, self.msg = status, msg


def _secret() -> str:
    s = os.environ.get("JWT_SECRET")
    if s:
        return s
    if os.environ.get("VERCEL"):
        raise AuthError(500, "JWT_SECRET is not set on the server")
    return "dhaaga-local-dev-only-secret-change-me"


def hash_password(password: str, salt: str | None = None) -> str:
    salt = salt or secrets.token_hex(16)
    dk = hashlib.pbkdf2_hmac("sha256", password.encode(), salt.encode(), ROUNDS).hex()
    return f"pbkdf2_sha256${ROUNDS}${salt}${dk}"


def check_password(password: str, stored: str | None) -> bool:
    if not stored:
        return False
    try:
        _, rounds, salt, dk = stored.split("$")
        got = hashlib.pbkdf2_hmac("sha256", password.encode(), salt.encode(), int(rounds)).hex()
        return hmac.compare_digest(got, dk)
    except ValueError:
        return False


def issue(user: dict) -> str:
    now = int(time.time())
    claims = {"sub": user["user_id"], "role": user["role"], "unit": user["unit_id"], "iat": now,
              "exp": now + TTL_S}
    return jwt.encode(claims, _secret(), algorithm=ALGO)


def user_id_from_header(authorization: str | None) -> str:
    if not authorization or not authorization.lower().startswith("bearer "):
        raise AuthError(401, "Sign in first")
    try:
        claims = jwt.decode(authorization.split(" ", 1)[1], _secret(), algorithms=[ALGO])
    except jwt.ExpiredSignatureError:
        raise AuthError(401, "Your session has ended. Sign in again.")
    except jwt.InvalidTokenError:
        raise AuthError(401, "Invalid sign-in token. Sign in again.")
    return claims["sub"]


def claims_from_header(authorization: str | None) -> dict:
    """Signed token claims without a database call (used by the read-only unit endpoints)."""
    if not authorization or not authorization.lower().startswith("bearer "):
        raise AuthError(401, "Sign in first")
    try:
        c = jwt.decode(authorization.split(" ", 1)[1], _secret(), algorithms=[ALGO])
    except jwt.ExpiredSignatureError:
        raise AuthError(401, "Your session has ended. Sign in again.")
    except jwt.InvalidTokenError:
        raise AuthError(401, "Invalid sign-in token. Sign in again.")
    return {"user_id": c["sub"], "role": c["role"], "unit_id": c.get("unit")}
