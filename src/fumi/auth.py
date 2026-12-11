"""Signing a request in the way its environment says: a browser session or an API key or nothing."""

import asyncio
from dataclasses import dataclass
from urllib.parse import urlsplit

from fumi import browser_cookies, session, store
from fumi.log import log, profiles


class AuthError(Exception):
    pass


@dataclass
class Credentials:
    headers: list[tuple[str, str]]
    applied: dict | None  # what the response view says was sent. Never the values.


def session_url(env: dict, url: str) -> str:
    """Where the browser keeps the session for url. A web app often signs in on its own site
    (app.example.com) and calls an API on another (api.example.com): its cookies are read there."""
    site = (env.get("auth") or {}).get("signed_in_at")
    return urlsplit(url)._replace(netloc=site).geturl() if site else url


def login_url(env: dict) -> str | None:
    """Where to sign in again when a browser session has expired, if the environment says."""
    path = (env.get("auth") or {}).get("login_path")
    return session_url(env, env["base_url"]).rstrip("/") + path if path else None


async def for_request(key: str, env: dict, url: str, headers: list[tuple[str, str]]) -> Credentials:
    """Headers to add. A header the user typed by hand always wins."""
    auth = env.get("auth") or {"type": "none"}
    have = {k.lower() for k, _ in headers}

    if auth["type"] == "browser" and "cookie" not in have:
        site = urlsplit(session_url(env, url)).hostname
        try:
            found = await asyncio.to_thread(browser_cookies.cookies_for, session_url(env, url), auth.get("browser", "brave"))
        except browser_cookies.BrowserCookieError as e:
            log.info("cookies for %s: %s [%s]", site, e, profiles(e.checked))
            raise AuthError(str(e))
        log.info("cookies for %s from %s %s [%s]", site, found.browser, found.profile, profiles(found.checked))
        jar = session.current(key, env["name"], session.parse(found.header))
        renewed = False
        if session.expired(jar):
            if session.can_renew(key):
                renewed = await session.renew(key, env, jar)
                if renewed:
                    jar = session.current(key, env["name"], jar)
            else:
                log.info("session expired and the spec has no POST .../refresh endpoint to renew it")
        return Credentials([("Cookie", session.header(jar))],
                           {"kind": "cookies", "from": f"{found.browser} ({found.profile})", "names": sorted(jar),
                            "site": site, "expired": session.expired(jar), **({"renewed": True} if renewed else {})})

    header = auth.get("header") or "X-API-Key"
    if auth["type"] == "api_key" and header.lower() not in have:
        value = store.secrets(key, env["name"]).get("api_key")
        if not value:
            raise AuthError(f"No API key saved for {env['name']}. Add one in the environment drawer.")
        return Credentials([(header, value)], {"kind": "api_key", "from": "~/.fumi secrets", "names": [header]})

    return Credentials([], None)
