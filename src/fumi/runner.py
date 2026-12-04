"""Running a flow: its steps in order, each sent like a single request, stopping at the first failure.

A run starts from the values captured so far, and what its steps capture is kept for later requests.
A protected environment asks for its name once, before any step.
"""

from fumi import dispatch, envs
from fumi.outgoing import Draft


def _failure(step: dict, result: dict) -> str | None:
    """Why the step failed, or None when it passed."""
    if "error" in result:
        return result["error"]
    want = (step.get("expect") or {}).get("status")
    if want and result["status"] != want:
        return f"expected {want}, got {result['status']} {result['reason']}"
    if not want and not 200 <= result["status"] < 300:
        return f"got {result['status']} {result['reason']}"
    if result["capture_errors"]:
        return "; ".join(result["capture_errors"])
    return None


async def run(key: str, env: dict, flow: dict, ops: dict[str, dict], confirm: str | None,
              known: dict[str, str] | None = None) -> dict:
    """known: values captured before the run. The result's captured holds only what this run captured."""
    gone = [n + 1 for n, s in enumerate(flow["steps"]) if s["op"] not in ops]
    if gone:
        return {"ok": False, "env": env["name"], "steps": [],
                "error": f"step {gone[0]}'s endpoint isn't in the spec{' any more' if len(gone) == 1 else ''}"}
    for step in flow["steps"]:  # ask once, before anything is sent
        envs.check_write(env, ops[step["op"]]["method"], confirm)

    captured: dict[str, str] = {}
    results = []
    for n, step in enumerate(flow["steps"]):
        result = await dispatch.call(key, env, ops[step["op"]], Draft.from_dict(step), {**(known or {}), **captured}, confirm)
        captured.update(result.get("captured", {}))
        why = _failure(step, result)
        results.append({"index": n, "op": step["op"], "ok": why is None, "why": why, "result": result})
        if why:
            break
    done = len(results) == len(flow["steps"]) and all(r["ok"] for r in results)
    return {"ok": done, "env": env["name"], "steps": results, "captured": captured}
