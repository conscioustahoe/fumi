"""Asking for a project folder with the Mac's own file window.

The page can't do this itself: a browser file picker hands over the file's contents but never where it lives,
and Fumi needs the path to read the project and follow its git branch.
"""

import asyncio
import sys
from pathlib import Path

CANCELLED = b"(-128)"  # what AppleScript says when the user clicks Cancel

# The path comes in as an argument, never pasted into the script text.
SCRIPT = [
    "on run argv",
    "activate",
    'return POSIX path of (choose folder with prompt "Open a project folder" '
    "default location (POSIX file (item 1 of argv) as alias))",
    "end run",
]

_busy = asyncio.Lock()


class PickerError(Exception):
    pass


def start_folder(recent: list[dict]) -> Path:
    """Where the window opens: next to the last project opened, or home."""
    for entry in recent:
        folder = Path(entry["path"]).parent
        if folder.is_dir():
            return folder
    return Path.home()


async def choose(start: Path) -> Path | None:
    """The folder the user picked or None when they cancelled."""
    if sys.platform != "darwin":
        raise PickerError("The file window only works on a Mac for now. Paste the folder's path instead.")
    if _busy.locked():
        raise PickerError("A file window is already open. It may be behind your browser.")
    args = [a for line in SCRIPT for a in ("-e", line)]
    async with _busy:
        proc = await asyncio.create_subprocess_exec(
            "osascript", *args, str(start),
            stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.PIPE,
        )
        out, err = await proc.communicate()
    if proc.returncode != 0:
        if CANCELLED in err:
            return None
        raise PickerError(f"Couldn't show the file window: {err.decode(errors='replace').strip()}")
    return Path(out.decode().strip().rstrip("/") or "/")
