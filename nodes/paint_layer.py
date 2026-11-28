"""Parse and load the paint layer referenced by the ArkSD Paint node.

The canvas uploads its paint layer through ComfyUI's own ``/upload/image``
route, so the value on the ``mask`` widget is a ``"name [type]"`` reference
rather than a path. The value travels inside a workflow, which makes it
untrusted input: every lookup stays inside the directory its type names.
"""

import os
import re

import folder_paths
from PIL import Image

REF_PATTERN = re.compile(r"(.+?)\s*\[([^\]]+)\]")


def parse_layer_ref(value: str) -> tuple[str, str, str] | None:
    """Split a ``"name [type]"`` reference into filename, subfolder and type."""
    text = (value or "").strip()
    if not text:
        return None

    match = REF_PATTERN.fullmatch(text)
    if match:
        name = match.group(1).strip()
        ref_type = match.group(2).strip()
    else:
        name = text
        ref_type = "input"

    if not name:
        return None
    if os.path.isabs(name) or name.startswith("/"):
        raise ValueError(f"paint layer reference must be relative: {value}")

    head, _, filename = name.rpartition("/")
    if not filename:
        return None
    subfolder = head
    parts = [part for part in (subfolder.split("/") if subfolder else []) + [filename]]
    if ".." in parts:
        raise ValueError(f"paint layer reference must not contain '..': {value}")

    return filename, subfolder, ref_type


def load_layer(value: str) -> Image.Image | None:
    """Load the paint layer as RGBA, or ``None`` when it cannot be resolved."""
    parsed = parse_layer_ref(value)
    if parsed is None:
        return None
    filename, subfolder, ref_type = parsed

    root = folder_paths.get_directory_by_type(ref_type)
    if root is None:
        return None

    path = os.path.abspath(os.path.join(root, subfolder, filename))
    if os.path.commonpath((root, path)) != root:
        return None
    if not os.path.isfile(path):
        return None

    with Image.open(path) as image:
        return image.convert("RGBA")
