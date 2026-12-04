"""ArkSD folder picker: run tkinter in a subprocess and read the chosen path."""

from nodes import folder_picker


def test_pick_folder_returns_empty_on_cancel(monkeypatch):
    monkeypatch.setattr(folder_picker, "_run_picker", lambda initial_dir="": "")
    assert folder_picker.pick_folder() == ""


def test_pick_folder_returns_path(monkeypatch):
    monkeypatch.setattr(folder_picker, "_run_picker", lambda initial_dir="": "/tmp/chosen")
    assert folder_picker.pick_folder() == "/tmp/chosen"


def test_pick_folder_passes_initial_dir(monkeypatch):
    seen = {}
    monkeypatch.setattr(folder_picker, "_run_picker", lambda initial_dir="": seen.setdefault("dir", initial_dir) or "")
    folder_picker.pick_folder("/tmp/start")
    assert seen["dir"] == "/tmp/start"
