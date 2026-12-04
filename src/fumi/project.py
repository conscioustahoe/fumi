"""The project's shared settings, kept in its repo at fumi/project.json so the team gets them on clone.

It says where the spec comes from and lists the environments. Never a key, a cookie or a personal value:
those stay in ~/.fumi (see store.py).
"""

import os
from pathlib import Path

from fumi import gitinfo
from fumi.files import read_json, write_json

DIR = "fumi"
CONFIG = "project.json"
SEARCH_DEPTH = 3
SKIP = {".git", "node_modules", ".venv", "venv", "dist", "build", "htmlcov", "__pycache__", DIR}


class ProjectError(Exception):
    pass


def fumi_dir(folder: Path) -> Path:
    return folder / DIR


def locate(path: str | Path) -> tuple[Path, str | None]:
    """The project folder for what the user opened, plus the spec file when they opened a file.

    A file opens the repo it lives in (or its folder outside git) with that file as the spec.
    """
    p = Path(path).expanduser().resolve()
    if p.is_dir():
        return p, None
    if p.is_file():
        folder = gitinfo.toplevel(p.parent) or p.parent
        return folder, str(p.relative_to(folder))
    raise ProjectError(f"{p} doesn't exist")


def load(folder: Path) -> dict:
    try:
        data = read_json(fumi_dir(folder) / CONFIG, {})
    except ValueError as e:
        raise ProjectError(f"{DIR}/{CONFIG} is not valid JSON: {e}")
    if not isinstance(data, dict):
        raise ProjectError(f"{DIR}/{CONFIG} must hold a JSON object")
    return data


def update(folder: Path, **changes) -> None:
    """Change some top-level keys and keep the rest as the team wrote them."""
    write_json(fumi_dir(folder) / CONFIG, {**load(folder), **changes})


def find_spec(folder: Path) -> str | None:
    """The shallowest openapi*.json in the folder, relative to it. None when there isn't one."""
    found: list[tuple[int, str]] = []
    for root, dirs, files in os.walk(folder):
        depth = len(Path(root).relative_to(folder).parts)
        dirs[:] = [] if depth >= SEARCH_DEPTH else sorted(d for d in dirs if d not in SKIP)
        found += [(depth, str(Path(root, f).relative_to(folder)))
                  for f in sorted(files) if f.lower().startswith("openapi") and f.lower().endswith(".json")]
    return min(found)[1] if found else None
