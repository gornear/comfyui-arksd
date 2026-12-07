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


import torch


def test_load_image_schema_lists_subfolder_files(input_dir):
    _touch(input_dir / "refs" / "a.png")
    schema = nodes_load.ArkSDLoadImage.define_schema()
    image_input = next(i for i in schema.inputs if i.id == "image")
    assert "refs/a.png" in image_input.options
    assert image_input.upload is None


def test_load_image_returns_image_and_mask(input_dir):
    from PIL import Image

    path = input_dir / "refs" / "a.png"
    path.parent.mkdir(parents=True, exist_ok=True)
    Image.new("RGB", (8, 8), (255, 0, 0)).save(path)
    out = nodes_load.ArkSDLoadImage.execute("a.png", "refs", True, 3)
    image, mask = out.result
    assert image.shape == (1, 8, 8, 3)
    assert image.dtype == torch.float32
    assert mask.shape[0] == 1


def test_load_image_validate_rejects_missing_file(input_dir):
    assert nodes_load.ArkSDLoadImage.validate_inputs("nope.png", "refs", True, 3) is not True


def test_load_audio_schema_lists_subfolder_files(input_dir):
    _touch(input_dir / "refs" / "a.mp3")
    schema = nodes_load.ArkSDLoadAudio.define_schema()
    audio_input = next(i for i in schema.inputs if i.id == "audio")
    assert "refs/a.mp3" in audio_input.options
    assert audio_input.upload is None


def test_load_audio_validate_rejects_missing_file(input_dir):
    assert nodes_load.ArkSDLoadAudio.validate_inputs("nope.mp3", "refs", True, 3) is not True


def test_load_video_schema_lists_subfolder_files(input_dir):
    _touch(input_dir / "refs" / "a.mp4")
    schema = nodes_load.ArkSDLoadVideo.define_schema()
    file_input = next(i for i in schema.inputs if i.id == "file")
    assert "refs/a.mp4" in file_input.options
    assert file_input.upload is None


def test_load_video_validate_rejects_missing_file(input_dir):
    assert nodes_load.ArkSDLoadVideo.validate_inputs("nope.mp4", "refs", True, 3) is not True


def test_nodes_are_registered():
    import importlib.util
    import sys
    from pathlib import Path

    root = Path(__file__).resolve().parent.parent
    spec = importlib.util.spec_from_file_location(
        "arksd_package", root / "__init__.py", submodule_search_locations=[str(root)]
    )
    package = importlib.util.module_from_spec(spec)
    sys.modules["arksd_package"] = package
    spec.loader.exec_module(package)
    assert package.NODE_CLASS_MAPPINGS["ArkSD_LoadImage"].__name__ == nodes_load.ArkSDLoadImage.__name__
    assert package.NODE_CLASS_MAPPINGS["ArkSD_LoadAudio"].__name__ == nodes_load.ArkSDLoadAudio.__name__
    assert package.NODE_CLASS_MAPPINGS["ArkSD_LoadVideo"].__name__ == nodes_load.ArkSDLoadVideo.__name__
    assert package.NODE_DISPLAY_NAME_MAPPINGS["ArkSD_LoadImage"] == "ArkSD Load Image"


def test_input_root_stays_allowed_when_roots_configured(input_dir, tmp_path_factory, monkeypatch):
    extra = tmp_path_factory.mktemp("extra")
    monkeypatch.setenv("ARKSD_LOAD_ROOTS", str(extra))
    _touch(input_dir / "a.png")
    assert nodes_load.list_files("", True, 3, ["image"]) == ["a.png"]


def test_quoted_root_is_accepted(input_dir, tmp_path_factory, monkeypatch):
    extra = tmp_path_factory.mktemp("extra")
    _touch(extra / "a.png")
    monkeypatch.setenv("ARKSD_LOAD_ROOTS", f'"{extra}"')
    assert nodes_load.list_files(str(extra), True, 3, ["image"]) == ["a.png"]


def test_location_case_insensitive(input_dir, tmp_path_factory, monkeypatch):
    import sys

    if sys.platform != "win32":
        pytest.skip("case-insensitive paths are a Windows behavior")
    extra = tmp_path_factory.mktemp("Extra")
    _touch(extra / "a.png")
    monkeypatch.setenv("ARKSD_LOAD_ROOTS", str(extra).upper())
    assert nodes_load.list_files(str(extra).lower(), True, 3, ["image"]) == ["a.png"]


def test_camera_raw_is_excluded(input_dir):
    _touch(input_dir / "a.png")
    _touch(input_dir / "raw.cr3")
    assert nodes_load.list_files("", True, 3, ["image"]) == ["a.png"]
