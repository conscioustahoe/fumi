"""Flows: named lists of steps kept in the repo at fumi/flows/<id>.json so the team shares them.

A step is an endpoint from the spec (by operation id) plus a draft: the values filled in for it, what to
capture from its response and what status to expect. Flow files never hold secrets.
"""

import json
import re
from pathlib import Path

from fumi import project, variables
from fumi.files import read_json, write_json

ID = re.compile(r"^[a-z0-9][a-z0-9-]{0,63}$")


class FlowError(Exception):
    def __init__(self, message: str, status: int = 400):
        super().__init__(message)
        self.status = status


def _dir(folder: Path) -> Path:
    return project.fumi_dir(folder) / "flows"


def _file(folder: Path, flow_id: str) -> Path:
    if not ID.match(flow_id):
        raise FlowError("flow ids use lowercase letters digits and -")
    return _dir(folder) / f"{flow_id}.json"


def slug(name: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")[:64] or "flow"


def _step(raw, n: int) -> dict:
    where = f"step {n + 1}"
    if not isinstance(raw, dict) or not isinstance(raw.get("op"), str) or not raw["op"]:
        raise FlowError(f"{where} needs an \"op\": the endpoint's operation id")
    params, headers, captures = raw.get("params") or {}, raw.get("headers") or [], raw.get("captures") or {}
    if not isinstance(params, dict):
        raise FlowError(f"{where}: \"params\" must be an object")
    if not isinstance(headers, list) or not all(isinstance(h, list) and len(h) == 2 for h in headers):
        raise FlowError(f"{where}: \"headers\" must be a list of [name, value] pairs")
    if not isinstance(captures, dict) or not all(variables.is_name(k) and isinstance(v, str) for k, v in captures.items()):
        raise FlowError(f"{where}: \"captures\" maps variable names to response paths")
    expect = raw.get("expect") or {}
    if not isinstance(expect, dict) or not isinstance(expect.get("status", 0), int):
        raise FlowError(f"{where}: \"expect\" can only say {{\"status\": 201}}")
    step = {"op": raw["op"], "params": {k: str(v) for k, v in params.items()},
            "headers": [[str(k), str(v)] for k, v in headers], "captures": dict(captures)}
    if raw.get("body") not in (None, ""):
        step["body"] = raw["body"]
    if expect.get("status"):
        step["expect"] = {"status": expect["status"]}
    return step


def check(raw) -> dict:
    """A clean copy of a flow. Raises FlowError saying what is wrong."""
    if not isinstance(raw, dict) or not isinstance(raw.get("name"), str) or not raw["name"].strip():
        raise FlowError("a flow needs a \"name\"")
    if not isinstance(raw.get("steps", []), list):
        raise FlowError("\"steps\" must be a list")
    return {"name": raw["name"].strip(), "steps": [_step(s, n) for n, s in enumerate(raw.get("steps", []))]}


def _body_for_file(body):
    """Text that is JSON is stored as JSON so the file diffs well. Text with a bare {{variable}} stays text."""
    if not isinstance(body, str):
        return body
    try:
        return json.loads(body)
    except ValueError:
        return body


def load_all(folder: Path) -> list[dict]:
    """Every flow in the repo. One that can't be read still shows, with its error."""
    out = []
    for f in sorted(_dir(folder).glob("*.json")) if _dir(folder).is_dir() else []:
        try:
            out.append({"id": f.stem, **check(read_json(f, {}))})
        except (ValueError, FlowError) as e:
            out.append({"id": f.stem, "name": f.stem, "steps": [], "error": str(e)})
    return out


def get(folder: Path, flow_id: str) -> dict:
    f = _file(folder, flow_id)
    if not f.is_file():
        raise FlowError(f"no flow {flow_id!r}", 404)
    try:
        return {"id": flow_id, **check(read_json(f, {}))}
    except ValueError as e:
        raise FlowError(f"fumi/flows/{flow_id}.json is not valid JSON: {e}")


def save(folder: Path, flow_id: str, raw: dict) -> dict:
    flow = check(raw)
    for step in flow["steps"]:
        if "body" in step:
            step["body"] = _body_for_file(step["body"])
    write_json(_file(folder, flow_id), flow)
    return {"id": flow_id, **flow}


def create(folder: Path, raw: dict) -> dict:
    """Save a new flow under an id made from its name, never over an existing one."""
    base = slug(check(raw)["name"])
    flow_id, n = base, 2
    while _file(folder, flow_id).exists():
        flow_id, n = f"{base}-{n}", n + 1
    return save(folder, flow_id, raw)


def delete(folder: Path, flow_id: str) -> None:
    _file(folder, flow_id).unlink(missing_ok=True)

