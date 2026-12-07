"""Open a native folder picker on the server host.

The picker runs in a short-lived subprocess so it never blocks the aiohttp
event loop. Windows uses PowerShell's FolderBrowserDialog because ComfyUI's
embedded Python ships without tkinter; other platforms use tkinter.
"""

import subprocess
import sys

_TK_SCRIPT = """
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

_PS_SCRIPT = """
Add-Type -AssemblyName System.Windows.Forms
$dialog = New-Object System.Windows.Forms.FolderBrowserDialog
$dialog.SelectedPath = '{initial}'
if ($dialog.ShowDialog() -eq [System.Windows.Forms.DialogResult]::OK) {{
    Write-Output $dialog.SelectedPath
}}
"""


def _run_tk(initial_dir: str) -> str:
    result = subprocess.run(
        [sys.executable, "-c", _TK_SCRIPT, initial_dir],
        capture_output=True,
        text=True,
        timeout=300,
    )
    if result.returncode != 0:
        detail = result.stderr.strip() or f"picker exited with code {result.returncode}"
        raise RuntimeError(detail)
    return result.stdout.strip()


def _run_powershell(initial_dir: str) -> str:
    # PowerShell -Command treats trailing args as script text, so inline the
    # initial path instead of passing it as an argument.
    script = _PS_SCRIPT.format(initial=initial_dir.replace("'", "''"))
    result = subprocess.run(
        ["powershell", "-NoProfile", "-STA", "-Command", script],
        capture_output=True,
        text=True,
        timeout=300,
    )
    if result.returncode != 0:
        detail = result.stderr.strip() or f"picker exited with code {result.returncode}"
        raise RuntimeError(detail)
    return result.stdout.strip()


def _run_picker(initial_dir: str = "") -> str:
    if sys.platform == "win32":
        return _run_powershell(initial_dir)
    return _run_tk(initial_dir)


def pick_folder(initial_dir: str = "") -> str:
    """Chosen absolute path, or "" when the user cancelled."""
    return _run_picker(initial_dir)
