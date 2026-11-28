import os

import pytest
from PIL import Image

from nodes import paint_layer


def test_parse_plain_name():
    assert paint_layer.parse_layer_ref("a.png") == ("a.png", "", "input")


def test_parse_with_subfolder_and_type():
    assert paint_layer.parse_layer_ref("sub/b.png [input]") == ("b.png", "sub", "input")


def test_parse_empty_returns_none():
    assert paint_layer.parse_layer_ref("") is None
    assert paint_layer.parse_layer_ref("   ") is None


def test_rejects_parent_traversal():
    with pytest.raises(ValueError):
        paint_layer.parse_layer_ref("../../etc/passwd [input]")
    with pytest.raises(ValueError):
        paint_layer.parse_layer_ref("a/../../x.png [input]")
    with pytest.raises(ValueError):
        paint_layer.parse_layer_ref("sub/../x.png [input]")


def test_accepts_nested_subfolder():
    assert paint_layer.parse_layer_ref("deep/sub/b.png [temp]") == ("b.png", "deep/sub", "temp")


def test_rejects_absolute_path():
    with pytest.raises(ValueError):
        paint_layer.parse_layer_ref("/etc/passwd [input]")


def test_load_returns_none_for_missing_file():
    assert paint_layer.load_layer("definitely-not-here.png [input]") is None


def test_load_reads_written_image(tmp_path, monkeypatch):
    monkeypatch.setattr(paint_layer.folder_paths, "get_input_directory", lambda: str(tmp_path))
    Image.new("RGBA", (4, 4), (255, 0, 0, 128)).save(tmp_path / "layer.png")
    image = paint_layer.load_layer("layer.png [input]")
    assert image is not None
    assert image.size == (4, 4)
    assert image.mode == "RGBA"
