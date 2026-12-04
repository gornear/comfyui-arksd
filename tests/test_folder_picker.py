"""ArkSD folder picker: run tkinter in a subprocess and read the chosen path."""

from nodes import folder_picker


def test_pick_folder_returns_empty_on_cancel(monkeypatch):
    monkeypatch.setattr(folder_picker, "_run_picker", lambda: "")
    assert folder_picker.pick_folder() == ""


def test_pick_folder_returns_path(monkeypatch):
    monkeypatch.setattr(folder_picker, "_run_picker", lambda: "/tmp/chosen")
    assert folder_picker.pick_folder() == "/tmp/chosen"
