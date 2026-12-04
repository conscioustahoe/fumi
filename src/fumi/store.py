"""Fumi's private files in ~/.fumi: recent projects, keys and per-user settings. Never shared through a repo."""

import hashlib
import os
import re
from pathlib import Path
from typing import Any

from fumi.files import read_json, write_json

MAX_RECENT = 12


def home() -> Path:
    root = Path(os.environ.get("FUMI_HOME", Path.home() / ".fumi"))
    root.mkdir(mode=0o700, parents=True, exist_ok=True)
    return root


def _read(path: Path, default: Any) -> Any:
    try:
        return read_json(path, default)
    except ValueError:
        return default


def _write(path: Path, data: Any) -> None:
    write_json(path, data, private=True)


def safe_name(name: str) -> str:
    return re.sub(r"[^A-Za-z0-9._-]+", "_", name) or "_"


def project_key(folder: Path) -> str:
    """Folder name plus a short hash of its full path so two projects never share state."""
    digest = hashlib.sha1(str(folder).encode()).hexdigest()[:8]
    return f"{safe_name(folder.name)}-{digest}"


def _project_dir(key: str) -> Path:
    return home() / "projects" / key


# ---- recent projects ----

def recent() -> list[dict]:
    return _read(home() / "recent.json", {"recent": []})["recent"]


def clear_recent() -> None:
    (home() / "recent.json").unlink(missing_ok=True)


def remember(entry: dict) -> None:
    rest = [r for r in recent() if r["path"] != entry["path"]]
    _write(home() / "recent.json", {"recent": [entry, *rest][:MAX_RECENT]})


# ---- UI state per branch ----

def branch_state(key: str, branch: str) -> dict:
    return _read(_project_dir(key) / "branches" / f"{safe_name(branch)}.json", {})


def save_branch_state(key: str, branch: str, data: dict) -> None:
    _write(_project_dir(key) / "branches" / f"{safe_name(branch)}.json", data)


# ---- per-user settings: the active environment and each environment's private part ----

def settings(key: str) -> dict:
    return _read(_project_dir(key) / "settings.json", {})


def save_settings(key: str, data: dict) -> None:
    _write(_project_dir(key) / "settings.json", data)


# ---- secrets: written here and never sent back to the page ----

def _secrets_file(key: str, env: str) -> Path:
    return home() / "secrets" / key / f"{safe_name(env)}.json"


def secrets(key: str, env: str) -> dict:
    return _read(_secrets_file(key, env), {})


def save_secret(key: str, env: str, name: str, value: str | None) -> None:
    data = secrets(key, env)
    if value:
        data[name] = value
    else:
        data.pop(name, None)
    _write(_secrets_file(key, env), data)


def delete_secrets(key: str, env: str) -> None:
    _secrets_file(key, env).unlink(missing_ok=True)
