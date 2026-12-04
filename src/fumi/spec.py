"""Checking that some bytes are an OpenAPI 3 document, and saying why when they aren't."""

import json
from pathlib import Path

MAX_BYTES = 20 * 1024 * 1024


class SpecError(Exception):
    pass


def parse(raw: bytes, name: str) -> dict:
    """The document in raw. name is how errors refer to where it came from."""
    if len(raw) > MAX_BYTES:
        raise SpecError(f"{name} is {len(raw) // (1024 * 1024)} MB and Fumi reads up to {MAX_BYTES // (1024 * 1024)} MB")
    try:
        doc = json.loads(raw)
    except UnicodeDecodeError:
        raise SpecError(f"{name} is not UTF-8 text")
    except json.JSONDecodeError as e:
        raise SpecError(f"{name} is not valid JSON: {e.msg} at line {e.lineno} column {e.colno}")
    return check(doc, name)


def check(doc, name: str) -> dict:
    """doc when it is an OpenAPI 3 document. Raises SpecError saying what is wrong with it."""
    if not isinstance(doc, dict) or not str(doc.get("openapi", "")).startswith("3"):
        raise SpecError(f"{name} is not an OpenAPI 3 document (no \"openapi\": \"3.x\" field)")
    if not isinstance(doc.get("paths", {}), dict):
        raise SpecError(f"{name} has a \"paths\" field that is not an object")
    return doc


def read(path: Path) -> dict:
    try:
        size = path.stat().st_size
    except FileNotFoundError:
        raise SpecError(f"{path.name} doesn't exist here")
    if size > MAX_BYTES:
        raise SpecError(f"{path.name} is {size // (1024 * 1024)} MB and Fumi reads up to {MAX_BYTES // (1024 * 1024)} MB")
    return parse(path.read_bytes(), path.name)
