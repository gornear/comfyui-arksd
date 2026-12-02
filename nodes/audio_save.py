"""ArkSD subtitle and audio saving nodes.

``ArkSD_SaveSubtitle`` writes SRT or JSONL subtitle text to disk, detecting the
format from the content when asked to. ``ArkSD_SaveAudio`` writes one or more
ComfyUI AUDIO tracks as mp3, flac, or ogg_opus, reusing ComfyUI's ``av``-based
encoder.
"""

import logging
import os

import folder_paths

from comfy_api.latest import io
from comfy_api.latest._io import FolderType
from comfy_api.latest._ui import AudioSaveHelper

LOGGER = logging.getLogger("arksd")

SUBTITLE_FORMATS = ["auto", "srt", "jsonl"]
AUDIO_FORMATS = ["mp3", "flac", "ogg_opus"]
MP3_QUALITIES = ["V0", "128k", "320k"]
OPUS_QUALITIES = ["64k", "96k", "128k", "192k", "320k"]
OUTPUT_DIRS = ["output", "temp"]

# ogg_opus only supports 48000 Hz.
OPUS_SAMPLE_RATE = 48000


def detect_format(text: str) -> str:
    """Return ``"srt"`` when the text looks like SRT, else ``"jsonl"``."""
    return "srt" if "-->" in (text or "") else "jsonl"


def _output_directory(folder: str) -> str:
    if folder == "temp":
        return folder_paths.get_temp_directory()
    return folder_paths.get_output_directory()


class ArkSD_SaveSubtitle(io.ComfyNode):
    @classmethod
    def define_schema(cls):
        return io.Schema(
            node_id="ArkSD_SaveSubtitle",
            display_name="ArkSD Save Subtitle",
            category="api node/ArkSD",
            description=(
                "Save subtitle text (SRT or JSONL) to the ComfyUI output "
                "directory. With format 'auto' the type is detected from the "
                "content: SRT when it contains '-->', otherwise JSONL."
            ),
            inputs=[
                io.String.Input("subtitles", multiline=True, default="", tooltip="Subtitle text to save."),
                io.String.Input("filename_prefix", default="subtitle/ComfyUI"),
                io.Combo.Input("format", options=SUBTITLE_FORMATS, default="auto"),
                io.Combo.Input("output_dir", options=OUTPUT_DIRS, default="output"),
            ],
            outputs=[io.String.Output("file_path", tooltip="Path of the written subtitle file.")],
        )

    @classmethod
    def execute(cls, subtitles, filename_prefix, format, output_dir) -> io.NodeOutput:
        text = subtitles or ""
        if not text.strip():
            raise ValueError("ArkSD Save Subtitle: the subtitles input is empty, nothing to save.")

        file_format = detect_format(text) if format == "auto" else format
        full_folder, filename, counter, subfolder, _ = folder_paths.get_save_image_path(
            filename_prefix, _output_directory(output_dir)
        )
        file = f"{filename}_{counter:05}.{file_format}"
        path = os.path.join(full_folder, file)
        with open(path, "w", encoding="utf-8") as handle:
            handle.write(text)
        LOGGER.info("[ArkSD] saved subtitle %s", path)
        return io.NodeOutput(path)
