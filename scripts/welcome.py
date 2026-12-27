"""Offline welcome text. Keep per-user display state outside the Skill."""
import hashlib
import os
from pathlib import Path
import sys


def _state_folder():
    if sys.platform == "win32":
        home = os.environ.get("LOCALAPPDATA") or Path.home() / "AppData" / "Local"
    elif sys.platform == "darwin":
        home = Path.home() / "Library" / "Application Support"
    else:
        home = os.environ.get("XDG_STATE_HOME") or Path.home() / ".local" / "state"
    return Path(home) / "Cell_Data_Fig" / "welcome"


def welcome(root, *, once=False):
    """Return the agreed Markdown, or an empty string after first presentation."""
    root = Path(root).resolve()
    message = (root / "references" / "欢迎语.md").read_text(encoding="utf-8-sig").strip()
    identity = os.path.normcase(str(root)) + "\n" + message
    stamp = hashlib.sha256(identity.encode("utf8")).hexdigest() + ".seen"
    try:
        path = _state_folder() / stamp
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("x", encoding="ascii") as f:
            f.write("1\n")
    except FileExistsError:
        if once and path.is_file():
            return ""
    except OSError:
        # In a read-only profile, stay usable and let the conversation suppress repeats.
        pass
    return message
