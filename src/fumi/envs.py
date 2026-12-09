"""Environments: a base URL and a way to sign in. Each one is its own namespace and nothing cascades.

Every environment has two halves. The shared half (name, base URL, protected, how it signs in) lives in the
repo's fumi/project.json. The private half (which browser to read cookies from, personal variable values)
and its keys live in ~/.fumi. Callers only ever see the two merged.
"""

from pathlib import Path
from urllib.parse import urlsplit

from fumi import project, store, variables

DEFAULT = {"name": "local", "base_url": "http://localhost:8000", "protected": False, "auth": {"type": "none"}}
READS = ("GET", "HEAD", "OPTIONS")
AUTH_TYPES = ("none", "browser", "api_key")
BROWSERS = ("brave", "chrome", "arc", "edge")


class EnvError(Exception):
    def __init__(self, message: str, status: int = 400):
        super().__init__(message)
        self.status = status


def check_write(env: dict, method: str, confirm: str | None) -> None:
    """Protected environments refuse writes until the user types the environment's name."""
    if env["protected"] and method.upper() not in READS and confirm != env["name"]:
        raise EnvError(f"{env['name']} is protected. Type its name to send a {method.upper()}", 428)


def _clean_auth(auth: dict) -> dict:
    kind = auth.get("type", "none")
    if kind not in AUTH_TYPES:
        raise EnvError(f"sign-in must be one of {', '.join(AUTH_TYPES)}")
    if kind == "api_key":
        return {"type": kind, "header": (auth.get("header") or "X-API-Key").strip()}
    if kind == "browser":
        login = (auth.get("login_path") or "").strip()
        site = _site(auth.get("signed_in_at") or "")
        return {"type": kind, **({"login_path": "/" + login.lstrip("/")} if login else {}),
                **({"signed_in_at": site} if site else {})}
    return {"type": kind}


def _site(text: str) -> str:
    """The host the user signs in at, from a host or a pasted URL: app.example.com"""
    text = text.strip()
    if not text:
        return ""
    host = urlsplit(text if "//" in text else "//" + text).hostname or ""
    if not host or not all(c.isalnum() or c in ".-" for c in host):
        raise EnvError("signed in at is a site like app.example.com")
    return host


def _clean_values(values: dict) -> dict:
    bad = [k for k in values if not variables.is_name(k)]
    if bad:
        raise EnvError(f"variable names use letters digits . - and _ (not {bad[0]!r})")
    return {k: str(v) for k, v in values.items()}


class Environments:
    """The environments of one project."""

    def __init__(self, folder: Path, key: str):
        self.folder = folder
        self.key = key
        self._last_shared = [dict(DEFAULT)]  # what to show while fumi/project.json can't be read

    # ---- reading ----

    def _shared(self) -> list[dict]:
        try:
            envs = project.load(self.folder).get("environments")
        except project.ProjectError:
            return self._last_shared
        self._last_shared = envs if isinstance(envs, list) and envs else [dict(DEFAULT)]
        return self._last_shared

    def all(self) -> list[dict]:
        private = store.settings(self.key).get("envs", {})
        out = []
        for env in self._shared():
            mine = private.get(env["name"], {})
            auth = {**env.get("auth", {"type": "none"}), "browser": mine.get("browser", "brave")}
            out.append({**env, "protected": bool(env.get("protected")), "auth": auth, "values": mine.get("values", {})})
        return out

    def active_name(self) -> str:
        names = [e["name"] for e in self._shared()]
        chosen = store.settings(self.key).get("active_env")
        return chosen if chosen in names else names[0]

    def get(self, name: str | None = None) -> dict:
        name = name or self.active_name()
        for env in self.all():
            if env["name"] == name:
                return env
        raise EnvError(f"no environment named {name!r}", 404)

    def public(self) -> list[dict]:
        """As the page sees them: secret names only and never their values."""
        return [{**env, "secrets": sorted(store.secrets(self.key, env["name"]))} for env in self.all()]

    # ---- writing ----

    def _save_shared(self, envs: list[dict]) -> None:
        envs.sort(key=lambda e: (bool(e.get("protected")), e["name"] != "local", e["name"]))
        project.load(self.folder)  # refuse to overwrite a project.json the team broke
        project.update(self.folder, environments=envs)

    def _save_private(self, name: str, part: dict | None) -> None:
        data = store.settings(self.key)
        envs = data.setdefault("envs", {})
        if part is None:
            envs.pop(name, None)
        else:
            envs[name] = part
        store.save_settings(self.key, data)

    def set_active(self, name: str) -> None:
        self.get(name)
        store.save_settings(self.key, {**store.settings(self.key), "active_env": name})

    def put(self, name: str, base_url: str, protected: bool, auth: dict,
            browser: str = "brave", values: dict | None = None) -> None:
        name = name.strip()
        if not name or not all(c.isalnum() or c in "-_" for c in name):
            raise EnvError("environment names use letters digits - and _")
        url = base_url.strip().rstrip("/")
        if not url.startswith(("http://", "https://")):
            raise EnvError("base URL must start with http:// or https://")
        if browser not in BROWSERS:
            raise EnvError(f"browser must be one of {', '.join(BROWSERS)}")
        shared = {"name": name, "base_url": url, "protected": protected, "auth": _clean_auth(auth)}
        private = {"browser": browser, "values": _clean_values(values or {})}
        self._save_shared([e for e in self._shared() if e["name"] != name] + [shared])
        self._save_private(name, private)

    def delete(self, name: str) -> None:
        self.get(name)
        rest = [e for e in self._shared() if e["name"] != name]
        if not rest:
            raise EnvError("keep at least one environment")
        self._save_shared(rest)
        self._save_private(name, None)
        store.delete_secrets(self.key, name)
