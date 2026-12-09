from fumi import auth, browser_cookies

API = {"name": "prod", "base_url": "https://api.example.com",
       "auth": {"type": "browser", "browser": "chrome", "signed_in_at": "app.example.com", "login_path": "/login"}}


async def test_cookies_come_from_the_site_signed_in_at(monkeypatch):
    asked = []

    def cookies_for(url, browser):
        asked.append(url)
        return browser_cookies.Found("id_token=t", ["id_token"], "Chrome", "Default")

    monkeypatch.setattr(browser_cookies, "cookies_for", cookies_for)
    creds = await auth.for_request("k", API, "https://api.example.com/superuser/entities", [])
    assert asked == ["https://app.example.com/superuser/entities"]
    assert creds.headers == [("Cookie", "id_token=t")] and creds.applied["site"] == "app.example.com"


def test_login_goes_to_the_site_signed_in_at():
    assert auth.login_url(API) == "https://app.example.com/login"
    same = {**API, "auth": {"type": "browser", "login_path": "/login"}}
    assert auth.login_url(same) == "https://api.example.com/login"
