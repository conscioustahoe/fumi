"""The open project: its spec, environments and flows, and a watcher that reloads them on edits and branch switches."""

import asyncio
import contextlib
import os
import time
from collections.abc import Awaitable, Callable
from pathlib import Path

from watchfiles import awatch

from fumi import flows, gitinfo, openapi, project, session, sources, spec, store
from fumi.envs import Environments

Publish = Callable[[dict], Awaitable[None]]
NO_BRANCH = "-"  # state key for a project that isn't in a git repo
SERVICE_RETRY_SECS = 10  # after a branch switch the local service restarts. Keep asking until it answers


class Workspace:
    def __init__(self, folder: Path, publish: Publish, opened: str | None = None):
        self.folder = folder
        self.opened = opened  # the spec file the user opened, if they opened a file
        self.key = store.project_key(folder)
        self.repo = gitinfo.toplevel(folder)
        self.name = folder.name
        self.git = gitinfo.state(self.repo) if self.repo else None
        self.envs = Environments(folder, self.key)
        self.source: sources.Source | None = None
        self.ops: list[dict] = []
        self.flows: list[dict] = []
        self.captured: dict[str, str] = {}  # values single sends captured. Gone when the project closes
        self.error: str | None = None  # why the spec couldn't be read
        self.project_error: str | None = None  # why fumi/project.json couldn't be read
        self.good: dict | None = None  # where the shown ops were read. Kept when a later read fails
        self.loaded_at: float | None = None
        self._config: dict = {}
        self._publish = publish
        self._lock = asyncio.Lock()
        self._stop = asyncio.Event()
        self._task: asyncio.Task | None = None

    @property
    def branch(self) -> str:
        return self.git.branch if self.git else NO_BRANCH

    def ops_by_id(self) -> dict[str, dict]:
        return {o["id"]: o for o in self.ops}

    def snapshot(self) -> dict:
        env = self.envs.get()
        return {
            "name": self.name,
            "folder": str(self.folder),
            "git": self.git is not None,
            "branch": self.branch,
            "sha": self.git.sha if self.git else None,
            "spec": {"kind": self.source.kind, "where": self.source.describe()} if self.source else None,
            "error": self.error,
            "project_error": self.project_error,
            "good": self.good,
            "loaded_at": self.loaded_at,
            "env": env["name"],
            "base_url": env["base_url"],
            "envs": self.envs.public(),
            "ops": self.ops,
            "flows": self.flows,
            "captured": self.captured,
        }

    # ---- reading ----

    def _read_config(self) -> None:
        try:
            self._config = project.load(self.folder)
            self.project_error = None
        except project.ProjectError as e:
            self.project_error = str(e)  # keep using the last config that could be read

    async def _read_spec(self, reason: str) -> dict:
        if not self.source:
            raise spec.SpecError("No OpenAPI file in this folder. Say where the spec comes from in the environment drawer.")
        deadline = time.monotonic() + (SERVICE_RETRY_SECS if reason == "branch" else 0)
        while True:
            try:
                return await self.source.read(self.key, self.envs.get())
            except sources.Unreachable:
                if time.monotonic() >= deadline:
                    raise
                await asyncio.sleep(1)

    async def reload(self, reason: str, spec_too: bool = True) -> None:
        """Read the project again. A spec that fails keeps the last good operations and says why."""
        async with self._lock:
            previous = self.ops if self.good else None
            if self.repo:
                self.git = gitinfo.state(self.repo)
            self._read_config()
            self.flows = flows.load_all(self.folder)
            source = sources.choose(self.folder, self._config.get("spec"), self.opened)
            diff = None
            if spec_too or source != self.source:
                self.source = source
                try:
                    self.ops = openapi.flatten(await self._read_spec(reason))
                    session.learn(self.key, self.ops)
                    self.error = None
                    self.good = {"branch": self.branch, "sha": self.git.sha if self.git else None}
                except spec.SpecError as e:
                    self.error = str(e)
                self.loaded_at = time.time()
                diff = None if self.error else openapi.diff(previous, self.ops)
        await self._publish({"type": "spec", "reason": reason, "diff": diff, "workspace": self.snapshot()})

    def set_source(self, kind: str, where: str) -> None:
        if kind not in ("file", "url") or not where.strip():
            raise project.ProjectError("say a file in the project or a URL path on the service")
        where = where.strip()
        if kind == "url":
            where = "/" + where.lstrip("/")
        elif not (self.folder / where).resolve().is_relative_to(self.folder):
            raise project.ProjectError("the spec file must be inside the project folder")
        project.update(self.folder, spec={kind: where})

    # ---- watching ----

    def start(self) -> None:
        self._task = asyncio.create_task(self._watch())

    async def stop(self) -> None:
        self._stop.set()
        if self._task:
            self._task.cancel()
            with contextlib.suppress(asyncio.CancelledError, Exception):
                await self._task

    def _heads(self) -> set[str]:
        gdir = gitinfo.git_dir(self.repo) if self.repo else None
        return {os.path.realpath(gdir / n) for n in ("HEAD", "packed-refs")} if gdir else set()

    def _watch_paths(self) -> tuple[Path, ...]:
        """Folders to watch, not recursively. HEAD catches every checkout."""
        fumi = project.fumi_dir(self.folder)
        paths = {self.folder, fumi, fumi / "flows"}
        if isinstance(self.source, sources.FileSource):
            paths.add(self.source.file.parent)
        if self.repo:
            paths.add(gitinfo.git_dir(self.repo))
        return tuple(sorted(p for p in paths if p.is_dir()))

    async def _watch(self) -> None:
        while not self._stop.is_set():
            paths = self._watch_paths()
            heads = self._heads()
            fumi = os.path.realpath(project.fumi_dir(self.folder))
            spec_file = os.path.realpath(self.source.file) if isinstance(self.source, sources.FileSource) else None

            def relevant(_change, path: str) -> bool:
                real = os.path.realpath(path)
                return real == spec_file or real in heads or real == fumi or real.startswith(fumi + os.sep)

            async for changes in awatch(*paths, watch_filter=relevant, debounce=300, recursive=False, stop_event=self._stop):
                touched = {os.path.realpath(p) for _, p in changes}
                if touched & heads:
                    await self.reload("branch")
                else:
                    await self.reload("change", spec_too=spec_file in touched)
                if self._watch_paths() != paths:
                    break  # a folder appeared or the spec moved: watch the new set
