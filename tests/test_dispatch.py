from fumi import auth, dispatch, sender
from fumi.outgoing import Outgoing

ENV = {"name": "prod", "base_url": "https://api.example.com", "auth": {"type": "browser", "login_path": "/login"}}
REQ = Outgoing("GET", "/things", [], [], None)


def fake(monkeypatch, status, names, expired=False):
    async def creds(key, env, url, headers):
        return auth.Credentials([("Cookie", "x=1")], {"kind": "cookies", "from": "Chrome (Default)", "names": names,
                                                     "site": "api.example.com", "expired": expired})

    async def send(base_url, req, max_body):
        return {"status": status, "reason": "Unauthorized" if status == 401 else "OK"}

    monkeypatch.setattr(auth, "for_request", creds)
    monkeypatch.setattr(sender, "send", send)


async def test_refused_cookies_name_what_was_sent(monkeypatch):
    fake(monkeypatch, 401, ["_ga", "csrf"])
    got = await dispatch.signed_send("k", ENV, REQ)
    refused = got["session_refused"]
    assert refused["login_url"] == "https://api.example.com/login"
    assert "Chrome (Default) cookies for api.example.com (_ga, csrf)" in refused["message"]
    assert "different site" in refused["message"]


async def test_long_cookie_lists_are_cut(monkeypatch):
    fake(monkeypatch, 401, [f"c{n}" for n in range(9)])
    got = await dispatch.signed_send("k", ENV, REQ)
    assert "(c0, c1, c2, c3, c4, c5 and 3 more)" in got["session_refused"]["message"]


async def test_no_refusal_on_success(monkeypatch):
    fake(monkeypatch, 200, ["id_token"])
    assert "session_refused" not in await dispatch.signed_send("k", ENV, REQ)




async def test_expired_session_says_sign_in_again(monkeypatch):
    fake(monkeypatch, 401, ["refresh_token"], expired=True)
    got = await dispatch.signed_send("k", ENV, REQ)
    assert "session at api.example.com has expired" in got["session_refused"]["message"]
