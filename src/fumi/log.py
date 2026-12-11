"""A line for each step of a send, so a failure someone else hits can be read afterwards.

Goes to the terminal and to ~/.fumi/fumi.log. Cookie and key names only, never their values.
"""

import logging
from logging.handlers import RotatingFileHandler

from fumi import store

log = logging.getLogger("fumi")


def setup() -> None:
    log.setLevel(logging.INFO)
    file = RotatingFileHandler(store.home() / "fumi.log", maxBytes=1024 * 1024, backupCount=2)
    file.setFormatter(logging.Formatter("%(asctime)s  %(message)s"))
    terminal = logging.StreamHandler()
    terminal.setFormatter(logging.Formatter("%(asctime)s  %(message)s", "%H:%M:%S"))
    log.addHandler(file)
    log.addHandler(terminal)


def profiles(checked: dict[str, list[str]]) -> str:
    return "; ".join(f"{p}: {', '.join(n) or 'none'}" for p, n in checked.items()) or "no profiles"
