"""Paint on an image and flatten the result.

The paint layer arrives as a file reference written by the node's canvas, so
this node only has to scale that layer onto the image and blend it by alpha.
Anything that cannot be resolved leaves the image untouched: a missing paint
file must not fail an otherwise runnable workflow.
"""

import logging

import numpy as np
import torch
from PIL import Image

from comfy_api.latest import io

from .paint_layer import load_layer

LOGGER = logging.getLogger("arksd")


def composite(image: torch.Tensor, mask_value: str) -> torch.Tensor:
    """Blend the paint layer described by ``mask_value`` onto ``image``."""
    layer = load_layer(mask_value)
    if layer is None:
        return image

    height, width = image.shape[1], image.shape[2]
    if layer.size != (width, height):
        layer = layer.resize((width, height), Image.LANCZOS)

    pixels = torch.from_numpy(np.asarray(layer, dtype=np.float32) / 255.0)
    alpha = pixels[..., 3:4].to(device=image.device, dtype=image.dtype)
    color = pixels[..., :3].to(device=image.device, dtype=image.dtype)

    # A fully opaque layer replaces the pixels; a transparent one changes
    # nothing; partial alpha blends, which is what soft brush edges need.
    return image * (1.0 - alpha) + color * alpha


class ArkSDPaintImage(io.ComfyNode):
    @classmethod
    def define_schema(cls):
        return io.Schema(
            node_id="ArkSD_Paint",
            display_name="ArkSD Paint",
            category="api node/ArkSD",
            description=(
                "Paint over the input image in the node and output the flattened "
                "result. Strokes are stored as a layer next to the workflow."
            ),
            inputs=[
                io.Image.Input("image"),
                io.String.Input(
                    "mask",
                    default="",
                    tooltip="Paint layer reference, written by the canvas.",
                ),
            ],
            outputs=[io.Image.Output("image")],
        )

    @classmethod
    def execute(cls, image, mask="") -> io.NodeOutput:
        return io.NodeOutput(composite(image, mask))
