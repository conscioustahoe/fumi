import base64
import json
import time

from fumi import auth, browser_cookies, sender, session

ENV = {"name": "prod", "base_url": "https://api.example.com",
       "auth": {"type": "browser", "browser": "chrome", "signed_in_at": "app.example.com"}}
OPS = [{"method": "POST", "path": "/superuser/auth/oauth/refresh"}, {"method": "GET", "path": "/things"}]


def jwt(exp: float) -> str:
    body = base64.urlsafe_b64encode(json.dumps({"exp": exp}).encode()).decode().rstrip("=")
    return f"h.{body}.s"


def browser(monkeypatch, header):
    names = [p.split("=")[0] for p in header.split("; ")]
    monkeypatch.setattr(browser_cookies, "cookies_for", lambda url, b: browser_cookies.Found(header, names, "Chrome", "Default"))


def service(monkeypatch, status=200, token=None):
    sent = []

    async def send(base_url, req, max_body):
        sent.append((req.method, req.path, dict(req.headers)["Cookie"]))
        return {"status": status, "headers": [["set-cookie", f"id_token={token}; HttpOnly; Path=/"]] if token else []}

    monkeypatch.setattr(sender, "send", send)
    return sent


def setup_function():
    session._renewed.clear()
    session.learn("k", OPS)


def test_refresh_endpoint_comes_from_the_spec():
    assert session._endpoints["k"] == "/superuser/auth/oauth/refresh"
    session.learn("k", OPS[1:])
    assert not session.can_renew("k")


def test_expired_means_refresh_token_without_a_live_token():
    assert session.expired({"refresh_token": "r"})
    assert session.expired({"refresh_token": "r", "id_token": jwt(time.time() - 10)})
    assert not session.expired({"refresh_token": "r", "id_token": jwt(time.time() + 600)})
    assert not session.expired({"_ga": "x"})


async def test_expired_session_is_renewed_before_sending(monkeypatch):
    fresh = jwt(time.time() + 3600)
    browser(monkeypatch, "refresh_token=r")
    sent = service(monkeypatch, token=fresh)
    creds = await auth.for_request("k", ENV, "https://api.example.com/things", [])
    assert sent == [("POST", "/superuser/auth/oauth/refresh", "refresh_token=r")]
    assert creds.headers == [("Cookie", f"refresh_token=r; id_token={fresh}")]
    assert creds.applied["renewed"] and not creds.applied["expired"]

    await auth.for_request("k", ENV, "https://api.example.com/things", [])
    assert len(sent) == 1  # the renewed token is reused while it lasts


async def test_live_session_is_left_alone(monkeypatch):
    browser(monkeypatch, f"refresh_token=r; id_token={jwt(time.time() + 600)}")
    sent = service(monkeypatch)
    creds = await auth.for_request("k", ENV, "https://api.example.com/things", [])
    assert sent == [] and "renewed" not in creds.applied


async def test_refused_renewal_reports_expired(monkeypatch):
    browser(monkeypatch, "refresh_token=dead")
    service(monkeypatch, status=401)
    creds = await auth.for_request("k", ENV, "https://api.example.com/things", [])
    assert creds.applied["expired"] and "renewed" not in creds.applied
