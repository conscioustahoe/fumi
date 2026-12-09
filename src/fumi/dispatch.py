"""Sending one request in an environment. A single send and every flow step go through call().

call() checks the protected-write rule, fills variables, signs the request, sends it and captures values
from the response. signed_send() is the signing-and-sending part on its own, also used to fetch a spec.
"""

from dataclasses import replace

from fumi import auth, envs, outgoing, sender, variables
from fumi.outgoing import Draft, Outgoing

MAX_NAMES = 6  # cookie names a refused-session message lists


async def signed_send(key: str, env: dict, req: Outgoing, max_body: int = sender.MAX_BODY) -> dict:
    url = env["base_url"] + "/" + req.path.lstrip("/")
    try:
        creds = await auth.for_request(key, env, url, req.headers)
    except auth.AuthError as e:
        return {"error": str(e), "auth_error": True}
    result = await sender.send(env["base_url"], replace(req, headers=[*req.headers, *creds.headers]), max_body)
    result["auth"] = creds.applied
    if result.get("status") == 401 and creds.applied and creds.applied["kind"] == "cookies":
        result["session_refused"] = {"message": refused_message(creds.applied), "login_url": auth.login_url(env)}
    return result


def refused_message(applied: dict) -> str:
    """Why a 401 came back after sending browser cookies. An expired session and one that lives on another
    site look the same from here: the browser drops expired cookies, so either way the right one is missing."""
    names = applied["names"]
    shown = ", ".join(names[:MAX_NAMES]) + (f" and {len(names) - MAX_NAMES} more" if len(names) > MAX_NAMES else "")
    return (f"The service refused your {applied['from']} cookies for {applied['site']} ({shown}). "
            "Your session may have expired, or you signed in on a different site.")


async def call(key: str, env: dict, op: dict, draft: Draft, captured: dict[str, str],
               confirm: str | None = None) -> dict:
    """Send op with draft's values. Values captured earlier win over the environment's own."""
    envs.check_write(env, op["method"], confirm)
    try:
        req = outgoing.build(op, draft, {**env["values"], **captured})
    except variables.MissingVariables as e:
        return {"error": str(e), "missing": e.names}
    except outgoing.BuildError as e:
        return {"error": str(e)}
    result = await signed_send(key, env, req)
    if "status" in result:
        result["captured"], result["capture_errors"] = variables.capture(result.get("json"), draft.captures)
    return result
