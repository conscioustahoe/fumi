"""Keeping a browser session alive.

A sign-in usually leaves two cookies: a short-lived token (often an hour) and a long-lived refresh token
that buys a new short one. When the short one has expired, the browser drops it and only the refresh
token is left. Fumi then buys a new token through the spec's refresh endpoint and keeps it in memory:
it can't write the browser's cookies, and the next renewal gets a new one anyway.
"""

import base64
import json
import time
from http.cookies import SimpleCookie

from fumi import sender
from fumi.log import log
from fumi.outgoing import Outgoing

LEEWAY = 30  # seconds: a token this close to expiring counts as expired

_endpoints: dict[str, str] = {}  # project key -> path of its spec's refresh endpoint
_renewed: dict[tuple[str, str], dict[str, str]] = {}  # (project key, environment) -> cookies a renewal gave


def learn(key: str, ops: list[dict]) -> None:
    """Remember the spec's refresh endpoint: a POST whose path ends in /refresh, one under auth first."""
    found = [o["path"] for o in ops if o["method"] == "POST" and o["path"].rstrip("/").endswith("/refresh")]
    found.sort(key=lambda p: "auth" not in p)
    if found:
        _endpoints[key] = found[0]
    else:
        _endpoints.pop(key, None)


def parse(header: str) -> dict[str, str]:
    return dict(p.split("=", 1) for p in header.split("; ") if "=" in p)


def header(jar: dict[str, str]) -> str:
    return "; ".join(f"{k}={v}" for k, v in jar.items())


def _expiry(value: str) -> float | None:
    """When a JWT expires, or None when the value isn't one."""
    parts = value.split(".")
    if len(parts) != 3:
        return None
    try:
        claims = json.loads(base64.urlsafe_b64decode(parts[1] + "=" * (-len(parts[1]) % 4)))
        return float(claims["exp"])
    except (ValueError, KeyError, TypeError):
        return None


def _live(value: str) -> bool:
    exp = _expiry(value)
    return exp is None or exp > time.time() + LEEWAY


def current(key: str, env: str, browser: dict[str, str]) -> dict[str, str]:
    """The browser's cookies with any still-valid renewed ones on top."""
    renewed = {k: v for k, v in _renewed.get((key, env), {}).items() if _live(v)}
    return {**browser, **renewed}


def expired(jar: dict[str, str]) -> bool:
    """A refresh token is there but no token that is still valid: the session needs renewing."""
    if not any("refresh" in name.lower() for name in jar):
        return False
    tokens = [v for k, v in jar.items() if "refresh" not in k.lower() and _expiry(v) is not None]
    return not any(_live(v) for v in tokens)


def can_renew(key: str) -> bool:
    return key in _endpoints


async def renew(key: str, env: dict, jar: dict[str, str]) -> bool:
    """Buy a new token with the refresh cookie. False when the service refused: sign in again."""
    got = await sender.send(env["base_url"], Outgoing("POST", _endpoints[key], [], [("Cookie", header(jar))], None),
                            64 * 1024)
    if not 200 <= got.get("status", 0) < 300:
        log.info("session expired; renewing through POST %s answered %s", _endpoints[key], got.get("status") or got.get("error"))
        _renewed.pop((key, env["name"]), None)
        return False
    fresh = SimpleCookie()
    for k, v in got["headers"]:
        if k.lower() == "set-cookie":
            try:
                fresh.load(v)
            except Exception:
                continue
    values = {name: m.value for name, m in fresh.items() if m.value}
    _renewed[(key, env["name"])] = {**_renewed.get((key, env["name"]), {}), **values}
    log.info("session expired; renewed through POST %s, got %s", _endpoints[key], ", ".join(values) or "no cookies")
    return bool(values)
