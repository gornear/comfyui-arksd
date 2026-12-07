"""Open a native folder picker on the server host.

tkinter cannot run on the aiohttp event loop thread, so the picker runs in a
short-lived subprocess and its stdout is the chosen path.
"""

import subprocess
import sys

_PICKER_SCRIPT = """
import sys
import tkinter
from tkinter import filedialog

initial = sys.argv[1] if len(sys.argv) > 1 else ""
root = tkinter.Tk()
root.withdraw()
root.attributes("-topmost", True)
print(filedialog.askdirectory(initialdir=initial or None) or "")
root.destroy()
"""


def _run_picker(initial_dir: str = "") -> str:
    result = subprocess.run(
        [sys.executable, "-c", _PICKER_SCRIPT, initial_dir],
        capture_output=True,
        text=True,
        timeout=300,
    )
    if result.returncode != 0:
        detail = result.stderr.strip() or f"picker exited with code {result.returncode}"
        raise RuntimeError(detail)
    return result.stdout.strip()


def pick_folder(initial_dir: str = "") -> str:
    """Chosen absolute path, or "" when the user cancelled."""
    return _run_picker(initial_dir)
