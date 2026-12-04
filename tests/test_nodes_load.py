"""ArkSD Load: list files under a chosen folder."""

import os

import pytest

from nodes import nodes_load


@pytest.fixture
def input_dir(tmp_path, monkeypatch):
    monkeypatch.setattr(nodes_load.folder_paths, "get_input_directory", lambda: str(tmp_path))
    monkeypatch.delenv("ARKSD_LOAD_ROOTS", raising=False)
    return tmp_path


def _touch(path):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(b"x")


def test_lists_root_files(input_dir):
    _touch(input_dir / "a.png")
    assert nodes_load.list_files("", False, 3, ["image"]) == ["a.png"]


def test_non_recursive_ignores_subfolders(input_dir):
    _touch(input_dir / "a.png")
    _touch(input_dir / "sub" / "b.png")
    assert nodes_load.list_files("", False, 3, ["image"]) == ["a.png"]


def test_recursive_lists_subfolders_with_relative_paths(input_dir):
    _touch(input_dir / "sub" / "b.png")
    assert nodes_load.list_files("", True, 3, ["image"]) == ["sub/b.png"]


def test_max_depth_limits_the_walk(input_dir):
    _touch(input_dir / "a" / "b" / "c" / "deep.png")
    _touch(input_dir / "a" / "b" / "c" / "d" / "deeper.png")
    assert nodes_load.list_files("", True, 3, ["image"]) == ["a/b/c/deep.png"]


def test_location_scopes_the_listing(input_dir):
    _touch(input_dir / "refs" / "a.png")
    _touch(input_dir / "other" / "b.png")
    assert nodes_load.list_files("refs", True, 3, ["image"]) == ["a.png"]


def test_same_name_in_two_subfolders_stays_distinct(input_dir):
    _touch(input_dir / "one" / "a.png")
    _touch(input_dir / "two" / "a.png")
    assert nodes_load.list_files("", True, 3, ["image"]) == ["one/a.png", "two/a.png"]


def test_hidden_files_are_skipped(input_dir):
    _touch(input_dir / ".hidden.png")
    _touch(input_dir / "a.png")
    assert nodes_load.list_files("", True, 3, ["image"]) == ["a.png"]


def test_content_type_filter_excludes_other_types(input_dir):
    _touch(input_dir / "a.png")
    _touch(input_dir / "b.mp3")
    assert nodes_load.list_files("", True, 3, ["image"]) == ["a.png"]


def test_missing_location_raises(input_dir):
    with pytest.raises(ValueError):
        nodes_load.list_files("nope", True, 3, ["image"])


def test_absolute_location_outside_roots_raises(input_dir, tmp_path_factory):
    outside = tmp_path_factory.mktemp("outside")
    _touch(outside / "a.png")
    with pytest.raises(ValueError):
        nodes_load.list_files(str(outside), True, 3, ["image"])


def test_absolute_location_inside_configured_root(input_dir, tmp_path_factory, monkeypatch):
    extra = tmp_path_factory.mktemp("extra")
    _touch(extra / "a.png")
    monkeypatch.setenv("ARKSD_LOAD_ROOTS", str(extra))
    assert nodes_load.list_files(str(extra), True, 3, ["image"]) == ["a.png"]


def test_unreadable_subfolder_is_skipped(input_dir):
    _touch(input_dir / "good" / "a.png")
    _touch(input_dir / "bad" / "b.png")
    os.chmod(input_dir / "bad", 0o000)
    try:
        assert nodes_load.list_files("", True, 3, ["image"]) == ["good/a.png"]
    finally:
        os.chmod(input_dir / "bad", 0o755)
