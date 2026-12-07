"""List files under a chosen folder for the ArkSD Load nodes.

The official Load nodes only see the root of ``input/``. These helpers walk a
chosen folder, gated by the ``ARKSD_LOAD_ROOTS`` allowlist, and return paths
relative to that folder.
"""

import hashlib
import os

import folder_paths
import numpy as np
import torch
from PIL import Image, ImageOps, ImageSequence
from comfy_api.latest import io, InputImpl

import comfy.model_management
import node_helpers
from comfy_api.latest._input_impl import VideoFromFile
from comfy_extras.nodes_audio import load as load_audio_file


# Extensions the Load nodes list, per content type. A MIME filter would also
# match camera raw (.cr3/.nef/.arw) and formats the browser cannot preview, so
# the list is an explicit allowlist instead.
CONTENT_EXTENSIONS = {
    "image": {".png", ".jpg", ".jpeg", ".webp", ".bmp", ".gif", ".tif", ".tiff", ".avif"},
    "video": {".mp4", ".mkv", ".mov", ".webm", ".avi", ".m4v", ".mpg", ".mpeg", ".wmv", ".flv"},
    "audio": {".mp3", ".wav", ".flac", ".ogg", ".opus", ".m4a", ".aac", ".wma", ".aiff", ".aif"},
}


def _allowed_extensions(content_types: list[str]) -> set[str]:
    allowed: set[str] = set()
    for content_type in content_types:
        allowed |= CONTENT_EXTENSIONS.get(content_type, set())
    return allowed


def allowed_roots() -> list[str]:
    """Absolute roots a location may point at. input/ is always allowed."""
    roots = [folder_paths.get_input_directory()]
    configured = os.environ.get("ARKSD_LOAD_ROOTS")
    if configured:
        # Windows `set VAR="path"` keeps the quotes in the value, so strip them.
        for part in configured.split(os.pathsep):
            part = part.strip().strip('"')
            if part:
                roots.append(os.path.abspath(part))
    return roots


def _within(root: str, target: str) -> bool:
    """Case-insensitive containment check (Windows paths are case-insensitive)."""
    if folder_paths.is_within_directory(root, target):
        return True
    return folder_paths.is_within_directory(os.path.normcase(root), os.path.normcase(target))


def resolve_location(location: str) -> str:
    """Absolute folder for location, raising ValueError when outside every allowed root."""
    input_dir = folder_paths.get_input_directory()
    if not location:
        target = input_dir
    elif os.path.isabs(location):
        target = location
    else:
        target = os.path.join(input_dir, location)
    target = os.path.abspath(target)
    if not any(_within(root, target) for root in allowed_roots()):
        raise ValueError(f"Location {location!r} is outside the allowed roots")
    return target


def list_files(location: str, recursive: bool, max_depth: int, content_types: list[str]) -> list[str]:
    """Sorted paths relative to location for matching files under it."""
    base = resolve_location(location)
    if not os.path.isdir(base):
        raise ValueError(f"Location does not exist: {location!r}")

    candidates: list[str] = []
    if recursive:
        for root, dirs, files in os.walk(base, onerror=lambda _: None):
            depth = len(os.path.relpath(root, base).split(os.sep)) if root != base else 0
            if depth >= max_depth:
                dirs[:] = []
            dirs[:] = [d for d in dirs if not d.startswith(".")]
            for name in files:
                if not name.startswith("."):
                    candidates.append(os.path.join(root, name))
    else:
        for name in os.listdir(base):
            path = os.path.join(base, name)
            if not name.startswith(".") and os.path.isfile(path):
                candidates.append(path)

    names = [os.path.relpath(path, base).replace(os.sep, "/") for path in candidates]
    allowed = _allowed_extensions(content_types)
    return sorted(name for name in names if os.path.splitext(name)[1].lower() in allowed)


class ArkSDLoadImage(io.ComfyNode):
    @classmethod
    def define_schema(cls):
        return io.Schema(
            node_id="ArkSD_LoadImage",
            display_name="ArkSD Load Image",
            category="api node/ArkSD",
            description=(
                "Load an image from any folder the server can read. The dropdown "
                "lists files under location, optionally recursing into subfolders."
            ),
            inputs=[
                io.Combo.Input(
                    "image",
                    options=list_files("", True, 3, ["image"]),
                    tooltip="Image file to load.",
                ),
                io.String.Input("location", default="", tooltip="Folder to list. Empty means the input/ root. Any absolute path inside ARKSD_LOAD_ROOTS is allowed."),
                io.Boolean.Input("recursive", default=True, tooltip="Scan subfolders of location."),
                io.Int.Input("max_depth", default=1, min=0, max=32, tooltip="How many subfolder levels to scan when recursive is on."),
            ],
            outputs=[
                io.Image.Output("image"),
                io.Mask.Output("mask"),
            ],
        )

    @classmethod
    def execute(cls, image, location, recursive, max_depth) -> io.NodeOutput:
        image_path = os.path.join(resolve_location(location), image)

        dtype = comfy.model_management.intermediate_dtype()
        device = comfy.model_management.intermediate_device()

        components = InputImpl.VideoFromFile(image_path).get_components()
        if components.images.shape[0] > 0:
            mask = (
                (1.0 - components.alpha[..., -1]).to(device=device, dtype=dtype)
                if components.alpha is not None
                else torch.zeros((components.images.shape[0], 64, 64), dtype=dtype, device=device)
            )
            return io.NodeOutput(components.images.to(device=device, dtype=dtype), mask)

        # Animated webp is not supported by pyav, so fall back to Pillow.
        img = node_helpers.pillow(Image.open, image_path)

        output_images = []
        output_masks = []
        w, h = None, None

        for i in ImageSequence.Iterator(img):
            i = node_helpers.pillow(ImageOps.exif_transpose, i)

            frame = i.convert("RGB")

            if len(output_images) == 0:
                w = frame.size[0]
                h = frame.size[1]

            if frame.size[0] != w or frame.size[1] != h:
                continue

            array = np.array(frame).astype(np.float32) / 255.0
            array = torch.from_numpy(array)[None,]
            if 'A' in i.getbands():
                mask = np.array(i.getchannel('A')).astype(np.float32) / 255.0
                mask = 1. - torch.from_numpy(mask)
            else:
                mask = torch.zeros((64, 64), dtype=torch.float32, device="cpu")
            output_images.append(array.to(dtype=dtype))
            output_masks.append(mask.unsqueeze(0).to(dtype=dtype))

        output_image = torch.cat(output_images, dim=0)
        output_mask = torch.cat(output_masks, dim=0)

        return io.NodeOutput(
            output_image.to(device=device, dtype=dtype),
            output_mask.to(device=device, dtype=dtype),
        )

    @classmethod
    def validate_inputs(cls, image, location, recursive, max_depth):
        if not os.path.isfile(os.path.join(resolve_location(location), image)):
            return "Invalid image file: {}".format(image)
        return True

    @classmethod
    def fingerprint_inputs(cls, image, location, recursive, max_depth):
        image_path = os.path.join(resolve_location(location), image)
        m = hashlib.sha256()
        with open(image_path, "rb") as f:
            m.update(f.read())
        return m.digest().hex()


class ArkSDLoadAudio(io.ComfyNode):
    @classmethod
    def define_schema(cls):
        return io.Schema(
            node_id="ArkSD_LoadAudio",
            display_name="ArkSD Load Audio",
            category="api node/ArkSD",
            description=(
                "Load an audio file from any folder the server can read. The "
                "dropdown lists files under location, optionally recursing into subfolders."
            ),
            inputs=[
                io.Combo.Input(
                    "audio",
                    options=list_files("", True, 3, ["audio", "video"]),
                    tooltip="Audio file to load.",
                ),
                io.String.Input("location", default="", tooltip="Folder to list. Empty means the input/ root. Any absolute path inside ARKSD_LOAD_ROOTS is allowed."),
                io.Boolean.Input("recursive", default=True, tooltip="Scan subfolders of location."),
                io.Int.Input("max_depth", default=1, min=0, max=32, tooltip="How many subfolder levels to scan when recursive is on."),
            ],
            outputs=[
                io.Audio.Output("audio"),
            ],
        )

    @classmethod
    def execute(cls, audio, location, recursive, max_depth) -> io.NodeOutput:
        waveform, sample_rate = load_audio_file(os.path.join(resolve_location(location), audio))
        return io.NodeOutput({"waveform": waveform.unsqueeze(0), "sample_rate": sample_rate})

    @classmethod
    def validate_inputs(cls, audio, location, recursive, max_depth):
        if not os.path.isfile(os.path.join(resolve_location(location), audio)):
            return "Invalid audio file: {}".format(audio)
        return True

    @classmethod
    def fingerprint_inputs(cls, audio, location, recursive, max_depth):
        audio_path = os.path.join(resolve_location(location), audio)
        m = hashlib.sha256()
        with open(audio_path, "rb") as f:
            m.update(f.read())
        return m.digest().hex()


class ArkSDLoadVideo(io.ComfyNode):
    @classmethod
    def define_schema(cls):
        return io.Schema(
            node_id="ArkSD_LoadVideo",
            display_name="ArkSD Load Video",
            category="api node/ArkSD",
            description=(
                "Load a video file from any folder the server can read. The "
                "dropdown lists files under location, optionally recursing into subfolders."
            ),
            inputs=[
                io.Combo.Input(
                    "file",
                    options=list_files("", True, 3, ["video"]),
                    tooltip="Video file to load.",
                ),
                io.String.Input("location", default="", tooltip="Folder to list. Empty means the input/ root. Any absolute path inside ARKSD_LOAD_ROOTS is allowed."),
                io.Boolean.Input("recursive", default=True, tooltip="Scan subfolders of location."),
                io.Int.Input("max_depth", default=1, min=0, max=32, tooltip="How many subfolder levels to scan when recursive is on."),
            ],
            outputs=[
                io.Video.Output("video"),
            ],
        )

    @classmethod
    def execute(cls, file, location, recursive, max_depth) -> io.NodeOutput:
        source = VideoFromFile(os.path.join(resolve_location(location), file))
        return io.NodeOutput(source)

    @classmethod
    def validate_inputs(cls, file, location, recursive, max_depth):
        if not os.path.isfile(os.path.join(resolve_location(location), file)):
            return "Invalid video file: {}".format(file)
        return True

    @classmethod
    def fingerprint_inputs(cls, file, location, recursive, max_depth):
        return os.path.getmtime(os.path.join(resolve_location(location), file))
