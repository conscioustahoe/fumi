"""Fumi's local server: the UI and a small JSON API. Routes stay thin and the modules do the work."""

import contextlib
import json
import time
import uuid
from pathlib import Path
from typing import Any, Literal

from fastapi import Depends, FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, JSONResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from fumi import auth, dispatch, flows, picker, project, runner, security, store, variables
from fumi.envs import EnvError
from fumi.events import Broadcaster
from fumi.outgoing import Draft
from fumi.workspace import Workspace

STATIC = Path(__file__).parent / "static"
MAX_BRANCH_STATE = 2_000_000


class OpenIn(BaseModel):
    path: str


class SourceIn(BaseModel):
    kind: Literal["file", "url"]
    where: str


class SendIn(BaseModel):
    env: str
    op: str
    params: dict[str, str] = {}
    headers: list[tuple[str, str]] = []
    body: str | None = None
    captures: dict[str, str] = {}
    confirm: str | None = None  # the env's name typed by the user for writes to a protected env


class AuthIn(BaseModel):
    type: Literal["none", "browser", "api_key"] = "none"
    header: str = "X-API-Key"
    login_path: str = ""
    signed_in_at: str = ""


class EnvIn(BaseModel):
    base_url: str
    protected: bool = False
    auth: AuthIn = AuthIn()
    browser: Literal["brave", "chrome", "arc", "edge"] = "brave"
    values: dict[str, str] = {}


class SecretIn(BaseModel):
    value: str | None = None


class ValueIn(BaseModel):
    value: str


class ActiveIn(BaseModel):
    name: str


class FlowIn(BaseModel):
    name: str
    steps: list[dict[str, Any]] = []


class RunIn(BaseModel):
    env: str
    confirm: str | None = None


class App:
    """One open project at a time plus the tabs listening for its events."""

    def __init__(self) -> None:
        self.events = Broadcaster()
        self.boot = uuid.uuid4().hex  # changes on every start, so open tabs know to load the new page
        self.ws: Workspace | None = None

    async def open(self, path: str | Path) -> Workspace:
        folder, opened = project.locate(path)
        await self.close(announce=False)
        self.ws = Workspace(folder, self.events.publish, opened)
        store.remember({"path": str(folder), "name": self.ws.name, "opened_at": time.time()})
        await self.ws.reload("open")
        self.ws.start()
        await self.events.publish({"type": "open", "workspace": self.ws.snapshot()})
        return self.ws

    async def close(self, announce: bool = True) -> None:
        if self.ws:
            await self.ws.stop()
            self.ws = None
            if announce:
                await self.events.publish({"type": "close"})

    def need(self) -> Workspace:
        if not self.ws:
            raise HTTPException(409, "no project open")
        return self.ws

    async def changed(self) -> dict:
        """Tell every tab the project changed and return what they now see."""
        snap = self.need().snapshot()
        await self.events.publish({"type": "workspace", "workspace": snap})
        return snap


class NoCacheFiles(StaticFiles):
    """Page files are always checked with the server, so a reload never runs code from an older Fumi."""

    async def get_response(self, path, scope):
        response = await super().get_response(path, scope)
        response.headers["Cache-Control"] = "no-cache"
        return response


def create_app(initial: Path | None = None) -> FastAPI:
    state = App()

    @contextlib.asynccontextmanager
    async def lifespan(_app):
        if initial:
            await state.open(initial)
        yield
        await state.close(announce=False)

    app = FastAPI(title="fumi", docs_url=None, redoc_url=None, openapi_url=None, lifespan=lifespan)
    app.state.events = state.events
    auth.notify = state.events.publish
    api = [Depends(security.check)]

    def refuse(status_of):
        async def handler(_request, e):
            return JSONResponse({"detail": str(e)}, status_code=status_of(e))
        return handler

    app.add_exception_handler(EnvError, refuse(lambda e: e.status))
    app.add_exception_handler(flows.FlowError, refuse(lambda e: e.status))
    app.add_exception_handler(project.ProjectError, refuse(lambda e: 400))
    app.add_exception_handler(picker.PickerError, refuse(lambda e: 400))

    # ---- projects ----

    @app.get("/api/session", dependencies=api)
    def session():
        return {"boot": state.boot, "recent": store.recent(), "workspace": state.ws.snapshot() if state.ws else None}

    @app.delete("/api/recent", dependencies=api)
    def clear_recent():
        store.clear_recent()
        return {"recent": []}

    @app.post("/api/pick", dependencies=api)
    async def pick_folder():
        path = await picker.choose(picker.start_folder(store.recent()))
        return {"path": str(path) if path else None}

    @app.post("/api/open", dependencies=api)
    async def open_project(body: OpenIn):
        return (await state.open(body.path)).snapshot()

    @app.post("/api/close", dependencies=api)
    async def close_project():
        await state.close()
        return {"ok": True}

    @app.post("/api/reload", dependencies=api)
    async def reload():
        ws = state.need()
        await ws.reload("reload")
        return ws.snapshot()

    @app.put("/api/spec-source", dependencies=api)
    async def set_source(body: SourceIn):
        ws = state.need()
        ws.set_source(body.kind, body.where)
        await ws.reload("source")
        return ws.snapshot()

    # ---- environments ----

    @app.put("/api/env/active", dependencies=api)
    async def set_active(body: ActiveIn):
        ws = state.need()
        ws.envs.set_active(body.name)
        if ws.source and ws.source.kind == "url":
            await ws.reload("env")  # each environment serves its own spec
        return await state.changed()

    @app.put("/api/envs/{name}", dependencies=api)
    async def put_env(name: str, body: EnvIn):
        state.need().envs.put(name, body.base_url, body.protected, body.auth.model_dump(), body.browser, body.values)
        return await state.changed()

    @app.delete("/api/envs/{name}", dependencies=api)
    async def delete_env(name: str):
        state.need().envs.delete(name)
        return await state.changed()

    @app.put("/api/envs/{name}/secrets/{secret}", dependencies=api)
    async def put_secret(name: str, secret: str, body: SecretIn):
        ws = state.need()
        ws.envs.get(name)
        store.save_secret(ws.key, name, secret, (body.value or "").strip() or None)
        return await state.changed()

    # ---- per-branch UI state ----

    @app.get("/api/branch-state", dependencies=api)
    def get_branch_state(branch: str):
        return store.branch_state(state.need().key, branch)

    @app.put("/api/branch-state", dependencies=api)
    async def put_branch_state(branch: str, request: Request):
        data = await request.json()
        if not isinstance(data, dict) or len(json.dumps(data)) > MAX_BRANCH_STATE:
            raise HTTPException(400, "branch state must be a JSON object under 2 MB")
        store.save_branch_state(state.need().key, branch, data)
        return {"ok": True}

    # ---- sending ----

    @app.post("/api/send", dependencies=api)
    async def send(body: SendIn):
        ws = state.need()
        env = ws.envs.get(body.env)
        op = ws.ops_by_id().get(body.op)
        if not op:
            raise HTTPException(404, f"no endpoint {body.op!r} in the spec")
        draft = Draft(body.params, body.headers, body.body, body.captures)
        result = await dispatch.call(ws.key, env, op, draft, ws.captured, body.confirm)
        if result.get("captured"):
            ws.captured.update(result["captured"])
            await state.changed()
        return {**result, "env": env["name"]}

    @app.put("/api/captured/{name}", dependencies=api)
    async def set_captured(name: str, body: ValueIn):
        """A value picked from a response by hand, ready for the next request."""
        if not variables.is_name(name):
            raise HTTPException(400, "variable names use letters digits . - and _")
        state.need().captured[name] = body.value
        return await state.changed()

    @app.delete("/api/captured", dependencies=api)
    async def clear_captured():
        state.need().captured.clear()
        return await state.changed()

    @app.delete("/api/captured/{name}", dependencies=api)
    async def forget_captured(name: str):
        state.need().captured.pop(name, None)
        return await state.changed()

    # ---- flows ----

    async def flows_changed() -> dict:
        ws = state.need()
        ws.flows = flows.load_all(ws.folder)
        return await state.changed()

    @app.post("/api/flows", dependencies=api)
    async def create_flow(body: FlowIn):
        flow = flows.create(state.need().folder, body.model_dump())
        return {"flow": flow["id"], "workspace": await flows_changed()}

    @app.put("/api/flows/{flow_id}", dependencies=api)
    async def save_flow(flow_id: str, body: FlowIn):
        flows.save(state.need().folder, flow_id, body.model_dump())
        return await flows_changed()

    @app.delete("/api/flows/{flow_id}", dependencies=api)
    async def delete_flow(flow_id: str):
        flows.delete(state.need().folder, flow_id)
        return await flows_changed()

    @app.post("/api/flows/{flow_id}/run", dependencies=api)
    async def run_flow(flow_id: str, body: RunIn):
        ws = state.need()
        run = await runner.run(ws.key, ws.envs.get(body.env), flows.get(ws.folder, flow_id), ws.ops_by_id(),
                               body.confirm, ws.captured)
        if run.get("captured"):
            ws.captured.update(run["captured"])
            await state.changed()
        return run

    # ---- page ----

    @app.get("/api/events", dependencies=api)
    async def events(request: Request):
        hello = {"type": "hello", "boot": state.boot}
        return StreamingResponse(state.events.stream(request.is_disconnected, hello), media_type="text/event-stream",
                                 headers={"Cache-Control": "no-store"})

    @app.get("/")
    def index():
        return FileResponse(STATIC / "index.html", headers={"Cache-Control": "no-store"})

    app.mount("/", NoCacheFiles(directory=STATIC), name="static")
    return app
