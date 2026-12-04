"""Open a native folder picker on the server host.

tkinter cannot run on the aiohttp event loop thread, so the picker runs in a
short-lived subprocess and its stdout is the chosen path.
"""

import subprocess
import sys

_PICKER_SCRIPT = """
import tkinter
from tkinter import filedialog

root = tkinter.Tk()
root.withdraw()
root.attributes("-topmost", True)
print(filedialog.askdirectory() or "")
root.destroy()
"""


def _run_picker() -> str:
    result = subprocess.run(
        [sys.executable, "-c", _PICKER_SCRIPT],
        capture_output=True,
        text=True,
        timeout=300,
    )
    if result.returncode != 0 and result.stderr.strip():
        raise RuntimeError(result.stderr.strip())
    return result.stdout.strip()


def pick_folder() -> str:
    """Chosen absolute path, or "" when the user cancelled."""
    return _run_picker()
