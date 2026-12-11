"""Signing a request in the way its environment says: a browser session or an API key or nothing."""

import asyncio
import time
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from urllib.parse import urlsplit

from fumi import browser_cookies, session, store
from fumi.log import log, profiles


# A browser keeps new cookies in memory and saves them to disk about 30 seconds later. Right after you sign
# in, Fumi keeps reading the cookie file for this long before it gives up.
WAIT_SECS = 30
POLL_SECS = 2

notify: Callable[[dict], Awaitable[None]] | None = None  # set by the server: tells the page Fumi is waiting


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
        return await _browser(key, env, url)

    header = auth.get("header") or "X-API-Key"
    if auth["type"] == "api_key" and header.lower() not in have:
        value = store.secrets(key, env["name"]).get("api_key")
        if not value:
            raise AuthError(f"No API key saved for {env['name']}. Add one in the environment drawer.")
        return Credentials([(header, value)], {"kind": "api_key", "from": "~/.fumi secrets", "names": [header]})

    return Credentials([], None)


async def _browser(key: str, env: dict, url: str) -> Credentials:
    """The browser's session for url, renewed when it has expired. When there is no usable session, waits a
    while for the browser to save one: you may have just signed in."""
    browser = (env.get("auth") or {}).get("browser", "brave")
    site = urlsplit(session_url(env, url)).hostname
    deadline, tried = None, set()
    while True:
        found, problem = None, None
        try:
            found = await asyncio.to_thread(browser_cookies.cookies_for, session_url(env, url), browser)
        except browser_cookies.BrowserCookieError as e:
            log.info("cookies for %s: %s [%s]", site, e, profiles(e.checked))
            if not e.missing:
                raise AuthError(str(e))
            problem = str(e)
        if found:
            log.info("cookies for %s from %s %s [%s]", site, found.browser, found.profile, profiles(found.checked))
            jar, renewed = await _renewed(key, env, session.current(key, env["name"], session.parse(found.header)), tried)
            if not session.expired(jar):
                return _cookies(found, jar, site, renewed)
        if deadline is None:
            deadline = time.monotonic() + WAIT_SECS
            label = browser_cookies.LABELS.get(browser, browser)
            log.info("waiting up to %ss for %s to save a sign-in to %s", WAIT_SECS, label, site)
            if notify:
                await notify({"type": "waiting", "message": f"Waiting for {label} to save your sign-in to {site}…"})
        if time.monotonic() >= deadline:
            if found:
                return _cookies(found, jar, site, renewed)  # send what there is: the 401 explains
            raise AuthError(problem)
        await asyncio.sleep(POLL_SECS)


async def _renewed(key: str, env: dict, jar: dict[str, str], tried: set[str]) -> tuple[dict[str, str], bool]:
    """jar, renewed when it has expired. Each refresh token is tried once."""
    if not session.expired(jar):
        return jar, False
    if not session.can_renew(key):
        log.info("session expired and the spec has no POST .../refresh endpoint to renew it")
        return jar, False
    refresh = session.header({k: v for k, v in jar.items() if "refresh" in k.lower()})
    if refresh in tried:
        return jar, False
    tried.add(refresh)
    if await session.renew(key, env, jar):
        return session.current(key, env["name"], jar), True
    return jar, False


def _cookies(found: browser_cookies.Found, jar: dict[str, str], site: str, renewed: bool) -> Credentials:
    return Credentials([("Cookie", session.header(jar))],
                       {"kind": "cookies", "from": f"{found.browser} ({found.profile})", "names": sorted(jar),
                        "site": site, "expired": session.expired(jar), **({"renewed": True} if renewed else {})})
