"""Where a project's spec comes from: a file in its folder, or the running service at a URL path.

fumi/project.json says which with {"file": "openapi.json"} or {"url": "/openapi.json"}. Without that Fumi
uses the file the user opened, then the first openapi*.json it finds in the folder.
"""

from dataclasses import dataclass
from pathlib import Path

from fumi import dispatch, project, spec
from fumi.outgoing import Outgoing


class Unreachable(spec.SpecError):
    """The service didn't answer. Worth trying again while it restarts."""


@dataclass(frozen=True)
class FileSource:
    folder: Path
    rel: str
    kind = "file"

    @property
    def file(self) -> Path:
        return self.folder / self.rel

    def describe(self) -> str:
        return self.rel

    async def read(self, key: str, env: dict) -> dict:
        return spec.read(self.file)


@dataclass(frozen=True)
class ServiceSource:
    path: str
    kind = "url"

    def describe(self) -> str:
        return self.path

    async def read(self, key: str, env: dict) -> dict:
        where = env["base_url"] + self.path
        got = await dispatch.signed_send(key, env, Outgoing("GET", self.path, [], [], None), spec.MAX_BYTES)
        if got.get("unreachable"):
            raise Unreachable(f"Can't reach {env['base_url']} to read {self.path}. Is the service running?")
        if "error" in got:
            raise spec.SpecError(f"Couldn't read {where}: {got['error']}")
        if got["status"] != 200:
            expired = " Your sign-in has expired: sign in again in the browser." if got.get("session_expired") else ""
            raise spec.SpecError(f"{where} answered {got['status']} {got['reason']}.{expired}")
        if got["truncated"]:
            raise spec.SpecError(f"{where} is larger than Fumi reads ({spec.MAX_BYTES // (1024 * 1024)} MB)")
        if got["json"] is None:
            raise spec.SpecError(f"{where} didn't answer with JSON")
        return spec.check(got["json"], where)


Source = FileSource | ServiceSource


def choose(folder: Path, configured: dict | None, opened: str | None) -> Source | None:
    configured = configured or {}
    if configured.get("url"):
        return ServiceSource("/" + str(configured["url"]).lstrip("/"))
    rel = configured.get("file") or opened or project.find_spec(folder)
    return FileSource(folder, rel) if rel else None
