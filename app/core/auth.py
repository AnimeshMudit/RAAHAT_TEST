"""Who is making this request, and a database connection limited to what they may see.

The person's own Supabase token is passed on to the database, so its access rules
(supabase/migrations/) decide what they can read, even if a route here has a mistake.
"""
import base64
import json
import logging
import os
from dataclasses import dataclass

import httpx
from dotenv import load_dotenv
from postgrest import SyncPostgrestClient

load_dotenv()

logger = logging.getLogger(__name__)
TIMEOUT = 10


class NotSignedIn(Exception):
    pass


class ServiceDown(Exception):
    pass


@dataclass
class Session:
    user_id: str
    db: SyncPostgrestClient


def supabase_url() -> str:
    return os.environ["SUPABASE_URL"].rstrip("/")


def public_key() -> str:
    """The public (anon) key. Refuses a secret key, because /api/config sends this to browsers."""
    key = os.getenv("SUPABASE_ANON_KEY") or os.environ["SUPABASE_KEY"]
    if key.startswith("sb_secret_") or _jwt_role(key) == "service_role":
        raise RuntimeError("SUPABASE_ANON_KEY must be the public key, not the secret or service_role key.")
    return key


def _jwt_role(key: str) -> str | None:
    try:
        payload = key.split(".")[1]
        return json.loads(base64.urlsafe_b64decode(payload + "=" * (-len(payload) % 4))).get("role")
    except (IndexError, ValueError):
        return None


def verify_token(token: str) -> str:
    """Ask Supabase whether the token is valid and return the user's id."""
    try:
        r = httpx.get(f"{supabase_url()}/auth/v1/user", timeout=TIMEOUT,
                      headers={"apikey": public_key(), "Authorization": f"Bearer {token}"})
    except httpx.HTTPError as e:
        logger.error("Login check failed: %s", type(e).__name__)
        raise ServiceDown from None
    if r.status_code in (400, 401, 403, 404):
        raise NotSignedIn
    if r.status_code != 200:
        logger.error("Login check failed: HTTP %s", r.status_code)
        raise ServiceDown
    return r.json()["id"]


def open_session(authorization: str | None) -> Session:
    scheme, _, token = (authorization or "").partition(" ")
    token = token.strip()
    if scheme.lower() != "bearer" or not token:
        raise NotSignedIn
    user_id = verify_token(token)
    # One connection per request, never shared, so one person's token can't be used for another.
    # It isn't closed here because a crisis message may still be saving after the reply is sent.
    db = SyncPostgrestClient(f"{supabase_url()}/rest/v1", timeout=TIMEOUT, retry_enabled=False,
                             headers={"apikey": public_key(), "Authorization": f"Bearer {token}"})
    return Session(user_id, db)
