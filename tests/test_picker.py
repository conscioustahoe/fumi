import asyncio

import pytest

from conftest import H
from fumi import picker


class FakeProc:
    def __init__(self, code: int, out: bytes = b"", err: bytes = b""):
        self.returncode, self._out, self._err = code, out, err

    async def communicate(self):
        return self._out, self._err


@pytest.fixture
def mac(monkeypatch):
    monkeypatch.setattr(picker.sys, "platform", "darwin")
    calls = []

    def answer(proc):
        async def fake_exec(*args, **_kw):
            calls.append(args)
            return proc
        monkeypatch.setattr(picker.asyncio, "create_subprocess_exec", fake_exec)
    answer.calls = calls
    return answer


async def test_returns_the_chosen_file(mac, tmp_path):
    mac(FakeProc(0, b"/Users/me/svc/openapi.json\n"))
    assert await picker.choose(tmp_path) == picker.Path("/Users/me/svc/openapi.json")
    assert mac.calls[0][0] == "osascript"
    assert mac.calls[0][-1] == str(tmp_path)  # passed as an argument, not inside the script


async def test_cancel_is_not_an_error(mac, tmp_path):
    mac(FakeProc(1, err=b"execution error: User canceled. (-128)"))
    assert await picker.choose(tmp_path) is None


async def test_other_failures_say_why(mac, tmp_path):
    mac(FakeProc(1, err=b"something broke"))
    with pytest.raises(picker.PickerError, match="something broke"):
        await picker.choose(tmp_path)


async def test_mac_only(monkeypatch, tmp_path):
    monkeypatch.setattr(picker.sys, "platform", "linux")
    with pytest.raises(picker.PickerError, match="Paste the file's path"):
        await picker.choose(tmp_path)


async def test_one_window_at_a_time(mac, tmp_path):
    release = asyncio.Event()

    class SlowProc(FakeProc):
        async def communicate(self):
            await release.wait()
            return b"/a.json\n", b""

    mac(SlowProc(0))
    first = asyncio.create_task(picker.choose(tmp_path))
    await asyncio.sleep(0)
    with pytest.raises(picker.PickerError, match="already open"):
        await picker.choose(tmp_path)
    release.set()
    assert await first == picker.Path("/a.json")


def test_starts_in_the_last_specs_folder(tmp_path):
    gone = {"path": str(tmp_path / "gone" / "openapi.json")}
    here = {"path": str(tmp_path / "openapi.json")}
    assert picker.start_folder([gone, here]) == tmp_path
    assert picker.start_folder([]) == picker.Path.home()


def test_pick_route(client, monkeypatch):
    async def chosen(_start):
        return picker.Path("/x/openapi.json")
    monkeypatch.setattr(picker, "choose", chosen)
    assert client.post("/api/pick", headers=H).json() == {"path": "/x/openapi.json"}

    async def cancelled(_start):
        return None
    monkeypatch.setattr(picker, "choose", cancelled)
    assert client.post("/api/pick", headers=H).json() == {"path": None}

    async def broken(_start):
        raise picker.PickerError("nope")
    monkeypatch.setattr(picker, "choose", broken)
    r = client.post("/api/pick", headers=H)
    assert r.status_code == 400 and r.json()["detail"] == "nope"
    assert client.post("/api/pick").status_code == 403  # no X-Fumi header
