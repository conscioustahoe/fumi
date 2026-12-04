"""Turning an endpoint and the values filled in for it into the request that goes out.

A Draft is what the user fills in for one endpoint. A single request and a flow step both carry one, so
they are built, filled with variables and sent the same way.
"""

import json
import re
from dataclasses import dataclass, field
from urllib.parse import quote

from fumi import variables

PATH_PARAM = re.compile(r"\{(\w+)\}")


class BuildError(Exception):
    pass


@dataclass
class Draft:
    params: dict[str, str] = field(default_factory=dict)
    headers: list[tuple[str, str]] = field(default_factory=list)
    body: str | None = None
    captures: dict[str, str] = field(default_factory=dict)

    @classmethod
    def from_dict(cls, d: dict) -> "Draft":
        body = d.get("body")
        if body is not None and not isinstance(body, str):
            body = json.dumps(body, indent=2)  # flow files may hold the body as JSON rather than text
        return cls(
            params={str(k): str(v) for k, v in (d.get("params") or {}).items()},
            headers=[(str(k), str(v)) for k, v in (d.get("headers") or [])],
            body=body,
            captures={str(k): str(v) for k, v in (d.get("captures") or {}).items()},
        )


@dataclass
class Outgoing:
    method: str
    path: str
    query: list[tuple[str, str]]
    headers: list[tuple[str, str]]
    body: str | None


def build(op: dict, draft: Draft, values: dict[str, str]) -> Outgoing:
    """The request for op with every {{variable}} filled. Raises MissingVariables or BuildError."""
    names = list(draft.params)
    header_pairs = [(k, v) for k, v in draft.headers if k.strip()]
    texts = [draft.params[n] for n in names] + [x for pair in header_pairs for x in pair] + [draft.body or ""]
    filled = variables.fill_all(texts, values)
    params = dict(zip(names, filled[: len(names)]))
    flat_headers = filled[len(names): len(names) + 2 * len(header_pairs)]
    headers = list(zip(flat_headers[::2], flat_headers[1::2]))
    body = filled[-1] if op.get("body") and (draft.body or "").strip() else None

    def path_value(m: re.Match) -> str:
        value = params.get(m.group(1), "").strip()
        if not value:
            raise BuildError(f"path parameter {m.group(1)!r} has no value")
        return quote(value, safe="")

    by_place = {p["name"]: p["in"] for p in op["params"]}
    return Outgoing(
        method=op["method"],
        path=PATH_PARAM.sub(path_value, op["path"]),
        query=[(n, v) for n, v in params.items() if by_place.get(n) == "query" and v != ""],
        headers=[(n, v) for n, v in params.items() if by_place.get(n) == "header" and v] + headers,
        body=body,
    )
