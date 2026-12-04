"""Variables: {{name}} in a request is filled in before sending, and values are captured from responses.

A capture names a value in a JSON response with a simple path: `id`, `data.0.id` or `items[0].id`.
"""

import json
import re
from typing import Any

NAME = r"[A-Za-z_][\w.-]*"
PATTERN = re.compile(r"\{\{\s*(" + NAME + r")\s*\}\}")
_NAME = re.compile(f"^{NAME}$")
_INDEX = re.compile(r"\[(\d+)\]")


def is_name(text: str) -> bool:
    return bool(_NAME.match(text))


class MissingVariables(Exception):
    def __init__(self, names: list[str]):
        super().__init__(f"No value for {', '.join('{{' + n + '}}' for n in names)}")
        self.names = names


def fill(text: str, values: dict[str, str]) -> str:
    missing = sorted({n for n in PATTERN.findall(text) if n not in values})
    if missing:
        raise MissingVariables(missing)
    return PATTERN.sub(lambda m: values[m.group(1)], text)


def fill_all(texts: list[str], values: dict[str, str]) -> list[str]:
    """Each text filled in. Every missing name across all of them is reported at once."""
    missing = sorted({n for t in texts for n in PATTERN.findall(t) if n not in values})
    if missing:
        raise MissingVariables(missing)
    return [fill(t, values) for t in texts]


def pick(data: Any, path: str) -> Any:
    """The value at path inside data. Raises KeyError naming the part that wasn't there."""
    keys = [k for k in _INDEX.sub(r".\1", path.strip().removeprefix("$").lstrip(".")).split(".") if k]
    if not keys:
        raise KeyError("empty path")
    node = data
    for k in keys:
        if isinstance(node, list) and k.isdigit() and int(k) < len(node):
            node = node[int(k)]
        elif isinstance(node, dict) and k in node:
            node = node[k]
        else:
            raise KeyError(k)
    return node


def as_text(value: Any) -> str:
    if isinstance(value, str):
        return value
    return json.dumps(value)


def _hint(body: Any, path: str) -> str:
    """Many APIs wrap the answer in one key like "data". Say so when the path works inside it."""
    if isinstance(body, dict) and len(body) == 1:
        (wrapper, inner), = body.items()
        try:
            pick(inner, path)
            return f". Try {wrapper}.{path.removeprefix('$').lstrip('.')}"
        except KeyError:
            pass
    return ""


def capture(body: Any, captures: dict[str, str]) -> tuple[dict[str, str], list[str]]:
    """Values for each capture name, and why each one that couldn't be read failed."""
    got: dict[str, str] = {}
    errors: list[str] = []
    for name, path in captures.items():
        if body is None:
            errors.append(f"{name}: the response has no JSON body")
            continue
        try:
            got[name] = as_text(pick(body, path))
        except KeyError as e:
            errors.append(f"{name}: no {e.args[0]!r} in the response at {path!r}{_hint(body, path)}")
    return got, errors
