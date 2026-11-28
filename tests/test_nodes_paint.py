import pytest
import torch
from PIL import Image

from nodes import nodes_paint


def make_image(height=8, width=8):
    return torch.zeros((1, height, width, 3), dtype=torch.float32)


def test_passthrough_without_layer(monkeypatch):
    monkeypatch.setattr(nodes_paint, "load_layer", lambda value: None)
    out = nodes_paint.composite(make_image(), "")
    assert out.shape == (1, 8, 8, 3)
    assert torch.equal(out, make_image())


def test_red_layer_paints_pixels(monkeypatch):
    layer = Image.new("RGBA", (8, 8), (255, 0, 0, 255))
    monkeypatch.setattr(nodes_paint, "load_layer", lambda value: layer)
    out = nodes_paint.composite(make_image(), "x.png [input]")
    assert out.shape == (1, 8, 8, 3)
    assert out[0, 0, 0, 0].item() == pytest.approx(1.0)
    assert out[0, 0, 0, 1].item() == pytest.approx(0.0)


def test_transparent_layer_leaves_image_untouched(monkeypatch):
    layer = Image.new("RGBA", (8, 8), (255, 0, 0, 0))
    monkeypatch.setattr(nodes_paint, "load_layer", lambda value: layer)
    out = nodes_paint.composite(make_image(), "x.png [input]")
    assert torch.allclose(out, make_image())


def test_layer_scaled_to_input_size(monkeypatch):
    layer = Image.new("RGBA", (4, 4), (255, 0, 0, 255))
    monkeypatch.setattr(nodes_paint, "load_layer", lambda value: layer)
    out = nodes_paint.composite(make_image(8, 8), "x.png [input]")
    assert out.shape == (1, 8, 8, 3)


def test_batch_frames_all_painted(monkeypatch):
    layer = Image.new("RGBA", (8, 8), (0, 0, 255, 255))
    monkeypatch.setattr(nodes_paint, "load_layer", lambda value: layer)
    image = torch.zeros((3, 8, 8, 3), dtype=torch.float32)
    out = nodes_paint.composite(image, "x.png [input]")
    assert out.shape == (3, 8, 8, 3)
    for frame in range(3):
        assert out[frame, 0, 0, 2].item() == pytest.approx(1.0)
