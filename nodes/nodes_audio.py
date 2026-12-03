"""ArkSD Seed Audio 1.5 generation nodes.

Seed Audio 1.5 is served by the synchronous Content Generation API. Its four
capabilities are mutually exclusive and selected by the ``role`` of each
``content`` item, so they are split across three nodes:

* ``ArkSD_Audio`` - text-to-audio and multimodal reference-to-audio. Both
  return a single audio, so the output is a plain AUDIO that connects to any
  native audio node.
* ``ArkSD_AudioSeparate`` - audio separation. Returns up to six tracks, so the
  output is a list.
* ``ArkSD_AudioDub`` - video dubbing. Takes a video and returns audio, an
  optional video, and subtitles.

Result URLs expire after 24 hours, so every artifact is downloaded in the same
execution that produced it.
"""

import io as _io
import logging

from comfy_api.latest import io

from comfy_api.latest._input_impl.video_types import VideoFromFile
from comfy_execution.graph_utils import ExecutionBlocker

from . import audio_client, audio_utils, config, image_utils
from .nodes_video import _normalize_audio, _normalize_video, _sorted_slots

LOGGER = logging.getLogger("arksd")

MODEL_ID = "doubao-seed-audio-1-5-261128"

# Raw pcm is not offered: it has no container header, so av cannot decode it.
OUTPUT_FORMATS = ["wav", "mp3", "ogg_opus"]
SAMPLE_RATES = ["8000", "16000", "24000", "32000", "44100", "48000"]
OPUS_SAMPLE_RATES = ["48000"]
SUBTITLE_MODES = ["none", "srt", "jsonl", "both"]

# The 30 target languages accepted by video dubbing.
TARGET_LANGUAGES = [
    "zh", "en", "ja", "ko", "de", "fr", "pt-BR", "th", "id", "vi",
    "ms", "fil", "it", "ru", "nl", "pl", "tr", "sv", "es-ES", "es-MX",
    "ar", "pt-PT", "fi", "da", "no", "cs", "hu", "el", "ro", "hi",
]

DIALOGUE_ENHANCEMENTS = ["off", "low", "medium", "high"]

# The API caps reference audio at 6 clips and 30 s each.
MAX_REFERENCE_AUDIOS = 6

# Seed Audio 1.5 accepts reference audio up to 30 s and separation audio up to
# 360 s. The video node's spec object carries the duration gate, so a small
# stand-in keeps _normalize_audio reusable without importing a video model.
_REFERENCE_AUDIO_LIMIT = 30
_SEPARATE_AUDIO_LIMIT = 360


class _AudioSpec:
    """Minimal spec for ``_normalize_audio``'s duration gate."""

    def __init__(self, model_id: str, duration_max: int):
        self.model_id = model_id
        self.duration_max = duration_max


REFERENCE_SPEC = _AudioSpec(MODEL_ID, _REFERENCE_AUDIO_LIMIT)
SEPARATE_SPEC = _AudioSpec(MODEL_ID, _SEPARATE_AUDIO_LIMIT)


def include_list(mode: str) -> list[str]:
    """Map a subtitle mode to the API's ``include`` entries."""
    if mode == "srt":
        return ["subtitles.srt"]
    if mode == "jsonl":
        return ["subtitles.jsonl"]
    if mode == "both":
        return ["subtitles.srt", "subtitles.jsonl"]
    return []


def dub_include_list(mode: str) -> list[str]:
    """Subtitle includes for dubbing, which also returns the source language.

    ``subtitles_source`` is a separate include entry from ``subtitles``, so
    both must be requested to get the translated and original subtitles.
    """
    return include_list(mode) + [f"subtitles_source.{fmt}" for fmt in _subtitle_formats(mode)]


def _subtitle_formats(mode: str) -> list[str]:
    if mode == "srt":
        return ["srt"]
    if mode == "jsonl":
        return ["jsonl"]
    if mode == "both":
        return ["srt", "jsonl"]
    return []


# ogg_opus only supports 48000 Hz, so the chosen rate is overridden for it.
OPUS_SAMPLE_RATE = 48000


def resolve_output_format(value) -> tuple[str, str]:
    """Return ``(output_format, sample_rate)`` from a DynamicCombo value.

    The value may arrive as a dict or a one-element list of dicts.
    """
    if isinstance(value, list):
        value = value[0]
    return value["output_format"], value["sample_rate"]


def _audio_config(params: dict) -> dict:
    sample_rate = int(params["sample_rate"])
    if params["output_format"] == "ogg_opus":
        sample_rate = OPUS_SAMPLE_RATE
    return {
        "sample_rate": sample_rate,
        "speech_rate": int(params["speech_rate"]),
        "loudness_rate": int(params["loudness_rate"]),
        "pitch_rate": int(params["pitch_rate"]),
    }


def build_audio_body(params: dict) -> dict:
    """Assemble a text-to-audio or reference-to-audio request body."""
    content: list[dict] = []
    if params.get("prompt"):
        content.append({"type": "text", "text": params["prompt"]})
    for url in params.get("audios") or []:
        content.append({"type": "audio_url", "audio_url": {"url": url}, "role": "reference_audio"})
    if params.get("image"):
        content.append({"type": "image_url", "image_url": {"url": params["image"]}, "role": "reference_image"})
    if params.get("video"):
        content.append({"type": "video_url", "video_url": {"url": params["video"]}, "role": "reference_video"})

    body: dict = {
        "model": MODEL_ID,
        "content": content,
        "output_format": params["output_format"],
        "audio_config": _audio_config(params),
        "watermark": bool(params["watermark"]),
    }
    include = include_list(params.get("include_subtitles") or "none")
    if include:
        body["include"] = include
    return body


def _parse_glossaries(text: str) -> list[dict]:
    """Parse ``source=target`` or bare ``source`` lines into glossary entries."""
    entries = []
    for line in (text or "").splitlines():
        line = line.strip()
        if not line:
            continue
        if "=" in line:
            source, target = line.split("=", 1)
            entries.append({"source": source.strip(), "target": target.strip()})
        else:
            entries.append({"source": line})
    return entries


def build_dub_body(params: dict) -> dict:
    """Assemble a video dubbing request body.

    Dubbing takes a video and no prompt. ``custom_subtitle`` and ``glossaries``
    are mutually exclusive, so passing both is refused before the request.
    """
    custom_subtitle = (params.get("custom_subtitle") or "").strip()
    glossaries = (params.get("glossaries") or "").strip()
    if custom_subtitle and glossaries:
        raise ValueError(
            "ArkSD Audio Dub: custom_subtitle and glossaries cannot be used "
            "together. Provide one or the other."
        )

    dubbing_config: dict = {
        "target_language": params["target_language"],
        "dialogue_enhancement": params["dialogue_enhancement"],
    }
    if custom_subtitle:
        dubbing_config["custom_subtitle"] = {"format": "srt", "url": custom_subtitle}
    elif glossaries:
        dubbing_config["glossaries"] = _parse_glossaries(glossaries)

    include = dub_include_list(params.get("include_subtitles") or "none")
    if params.get("include_video"):
        include.append("video_url")

    # Dubbing rejects audio_config, so it is omitted rather than sent.
    body: dict = {
        "model": MODEL_ID,
        "content": [
            {"type": "video_url", "video_url": {"url": params["video"]}, "role": "dubbing_video"}
        ],
        "output_format": params["output_format"],
        "dubbing_config": dubbing_config,
        "watermark": bool(params["watermark"]),
    }
    if include:
        body["include"] = include
    return body


def build_separate_body(params: dict) -> dict:
    """Assemble an audio separation request body.

    Separation does not accept ``audio_config``, so it is omitted rather than
    sent with defaults.
    """
    content: list[dict] = []
    if params.get("prompt"):
        content.append({"type": "text", "text": params["prompt"]})
    content.append({"type": "audio_url", "audio_url": {"url": params["audio"]}, "role": "separate_audio"})
    return {
        "model": MODEL_ID,
        "content": content,
        "output_format": params["output_format"],
        "watermark": bool(params["watermark"]),
    }


def track_info_text(audios: list[dict]) -> str:
    """Describe each separated track as ``"<n>. <type> - <description>"``."""
    lines = []
    for index, entry in enumerate(audios, start=1):
        lines.append(f"{index}. {entry.get('type', '')} - {entry.get('description', '')}")
    return "\n".join(lines)


async def _download_subtitles(response: dict, key: str) -> str:
    """Download the first subtitle artifact under ``key`` as text, or ''."""
    entries = audio_client.subtitle_urls(response, key)
    if not entries:
        return ""
    data = await audio_client.download(entries[0]["url"])
    return data.decode("utf-8", errors="replace")


class ArkSD_Audio(io.ComfyNode):
    @classmethod
    def define_schema(cls):
        return io.Schema(
            node_id="ArkSD_Audio",
            display_name="ArkSD Audio",
            category="api node/ArkSD",
            description=(
                "Doubao Seed Audio 1.5 text-to-audio and multimodal "
                "reference-to-audio. Returns one audio track. Reference audio "
                "clones a voice, a reference image matches a voice to a face, "
                "and a reference video drives the generated audio."
            ),
            inputs=[
                io.Combo.Input(
                    "api_key_name",
                    options=config.list_api_key_names() or ["<none>"],
                    tooltip="Which entry of api_keys.json to use.",
                ),
                io.Combo.Input(
                    "task_type",
                    options=["text", "reference"],
                    default="text",
                    tooltip="text: prompt only. reference: prompt plus reference material.",
                ),
                io.String.Input(
                    "prompt",
                    multiline=True,
                    default="",
                    tooltip=(
                        "Describe the audio. To generate speech you must write the "
                        "exact lines; the model does not invent dialogue."
                    ),
                ),
                io.Autogrow.Input(
                    "reference_audios",
                    optional=True,
                    template=io.Autogrow.TemplatePrefix(
                        input=io.MultiType.Input("reference_audio", [io.Audio, io.String]),
                        prefix="reference_audio_",
                        min=0,
                        max=MAX_REFERENCE_AUDIOS,
                    ),
                    tooltip=(
                        "Reference audio: a ComfyUI AUDIO (inlined as WAV) or a "
                        "URL / speaker:// / file:// string. Up to 6 clips, 30 s each."
                    ),
                ),
                io.MultiType.Input(
                    "reference_image",
                    [io.Image, io.String],
                    optional=True,
                    tooltip="Reference image: a ComfyUI IMAGE or a URL string. Cannot be combined with audio or video.",
                ),
                io.String.Input(
                    "reference_video",
                    default="",
                    optional=True,
                    tooltip="Reference video URL. Ark requires a web url, so a local file is not accepted.",
                ),
                io.DynamicCombo.Input(
                    "output_format",
                    options=[
                        io.DynamicCombo.Option(
                            fmt,
                            [io.Combo.Input("sample_rate", options=OPUS_SAMPLE_RATES if fmt == "ogg_opus" else SAMPLE_RATES, default="48000" if fmt == "ogg_opus" else "44100")],
                        )
                        for fmt in OUTPUT_FORMATS
                    ],
                    tooltip="ogg_opus only supports 48000 Hz.",
                ),
                io.Int.Input("speech_rate", default=0, min=-50, max=100, step=1, tooltip="Speed adjustment."),
                io.Int.Input("loudness_rate", default=0, min=-50, max=100, step=1, tooltip="Volume adjustment."),
                io.Int.Input("pitch_rate", default=0, min=-12, max=12, step=1, tooltip="Pitch adjustment."),
                io.Boolean.Input("watermark", default=False, tooltip="Add the audio rhythm watermark."),
                io.Combo.Input(
                    "include_subtitles",
                    options=SUBTITLE_MODES,
                    default="none",
                    tooltip="Also return subtitles for the generated audio.",
                ),
                io.Int.Input("timeout", default=600, min=30, max=3600, step=10, tooltip="HTTP timeout in seconds."),
            ],
            outputs=[
                io.Audio.Output("audio"),
                io.String.Output("subtitles", tooltip="SRT or JSONL text, empty when not requested."),
                io.Int.Output("duration_ms", tooltip="Generated audio duration in milliseconds."),
            ],
        )

    @classmethod
    async def execute(cls, **kwargs) -> io.NodeOutput:
        api_key = config.get_api_key(kwargs["api_key_name"])

        audios = [
            _normalize_audio(value, index, REFERENCE_SPEC)
            for index, value in enumerate(_sorted_slots(kwargs.get("reference_audios")))
        ]
        image = kwargs.get("reference_image")
        if image is not None:
            image = image if isinstance(image, str) else image_utils.normalize_image(image, "reference_image")
        video = kwargs.get("reference_video") or None
        if video is not None:
            video = _normalize_video(video, 0, REFERENCE_SPEC)

        output_format, sample_rate = resolve_output_format(kwargs["output_format"])
        params = {
            "prompt": kwargs.get("prompt") or "",
            "audios": audios,
            "image": image,
            "video": video,
            "output_format": output_format,
            "sample_rate": sample_rate,
            "speech_rate": kwargs["speech_rate"],
            "loudness_rate": kwargs["loudness_rate"],
            "pitch_rate": kwargs["pitch_rate"],
            "watermark": kwargs["watermark"],
            "include_subtitles": kwargs["include_subtitles"],
        }
        body = build_audio_body(params)
        LOGGER.info(
            "[ArkSD] audio request (task=%s, refs=%d/%s/%s)",
            kwargs["task_type"],
            len(audios),
            "yes" if image else "no",
            "yes" if video else "no",
        )
        response = await audio_client.generate(api_key, body, timeout=float(kwargs["timeout"]))

        audio = audio_utils.decode_audio(await audio_client.download(audio_client.audio_urls(response)[0]["url"]))
        subtitles = await _download_subtitles(response, "subtitles")
        duration_ms = int((response.get("usage") or {}).get("duration_ms") or 0)
        return io.NodeOutput(audio, subtitles, duration_ms)


class ArkSD_AudioSeparate(io.ComfyNode):
    @classmethod
    def define_schema(cls):
        return io.Schema(
            node_id="ArkSD_AudioSeparate",
            display_name="ArkSD Audio Separate",
            category="api node/ArkSD",
            description=(
                "Doubao Seed Audio 1.5 audio separation. Splits one audio into "
                "up to six tracks (speaker / sfx / bgm / composite). The audio "
                "output is a list; connect it to ArkSD Save Audio to write every "
                "track, or to a list-aware node."
            ),
            inputs=[
                io.Combo.Input(
                    "api_key_name",
                    options=config.list_api_key_names() or ["<none>"],
                    tooltip="Which entry of api_keys.json to use.",
                ),
                io.String.Input(
                    "prompt",
                    multiline=True,
                    default="",
                    tooltip=(
                        "Describe the split, e.g. 'separate vocals and BGM'. Name "
                        "several categories in one track to get a composite track."
                    ),
                ),
                io.MultiType.Input(
                    "audio",
                    [io.Audio, io.String],
                    tooltip="Audio to split: a ComfyUI AUDIO (inlined as WAV) or a URL / file:// string.",
                ),
                io.Combo.Input("output_format", options=OUTPUT_FORMATS, default="wav"),
                io.Boolean.Input("watermark", default=False, tooltip="Add the audio rhythm watermark."),
                io.Int.Input("timeout", default=600, min=30, max=3600, step=10, tooltip="HTTP timeout in seconds."),
            ],
            outputs=[
                io.Audio.Output("audio", is_output_list=True),
                io.String.Output("track_info", tooltip="One line per track: '<n>. <type> - <description>'."),
                io.Int.Output("duration_ms", tooltip="Total separated audio duration in milliseconds."),
            ],
        )

    @classmethod
    async def execute(cls, **kwargs) -> io.NodeOutput:
        api_key = config.get_api_key(kwargs["api_key_name"])
        audio_ref = _normalize_audio(kwargs["audio"], 0, SEPARATE_SPEC)
        body = build_separate_body({
            "prompt": kwargs.get("prompt") or "",
            "audio": audio_ref,
            "output_format": kwargs["output_format"],
            "watermark": kwargs["watermark"],
        })
        LOGGER.info("[ArkSD] separation request")
        response = await audio_client.generate(api_key, body, timeout=float(kwargs["timeout"]))

        entries = audio_client.audio_urls(response)
        tracks = []
        for entry in entries:
            track = audio_utils.decode_audio(await audio_client.download(entry["url"]))
            track["track_type"] = entry.get("type", "")
            tracks.append(track)
        duration_ms = int((response.get("usage") or {}).get("duration_ms") or 0)
        LOGGER.info("[ArkSD] separation returned %d tracks", len(tracks))
        return io.NodeOutput(tracks, track_info_text(entries), duration_ms)


class ArkSD_AudioDub(io.ComfyNode):
    @classmethod
    def define_schema(cls):
        return io.Schema(
            node_id="ArkSD_AudioDub",
            display_name="ArkSD Audio Dub",
            category="api node/ArkSD",
            description=(
                "Doubao Seed Audio 1.5 video dubbing. Replaces the video's "
                "soundtrack with a dub in the target language. By default the "
                "model translates the original speech; supply a subtitle URL to "
                "dub strictly to that text and timeline instead."
            ),
            inputs=[
                io.Combo.Input(
                    "api_key_name",
                    options=config.list_api_key_names() or ["<none>"],
                    tooltip="Which entry of api_keys.json to use.",
                ),
                io.String.Input(
                    "video",
                    default="",
                    tooltip="Video URL (HTTP(S) or tos://). Ark requires a web url, so a local file is not accepted.",
                ),
                io.Combo.Input("target_language", options=TARGET_LANGUAGES, default="en"),
                io.Combo.Input("dialogue_enhancement", options=DIALOGUE_ENHANCEMENTS, default="off"),
                io.String.Input(
                    "custom_subtitle",
                    default="",
                    optional=True,
                    tooltip=(
                        "SRT file URL to dub to. When set, the model skips "
                        "translation and no subtitles are returned. Mutually "
                        "exclusive with glossaries."
                    ),
                ),
                io.String.Input(
                    "glossaries",
                    multiline=True,
                    default="",
                    optional=True,
                    tooltip=(
                        "One term per line: 'source=target' for a translation, or "
                        "'source' for a hotword. Mutually exclusive with custom_subtitle."
                    ),
                ),
                io.Combo.Input("output_format", options=OUTPUT_FORMATS, default="wav"),
                io.Boolean.Input("watermark", default=False, tooltip="Add the audio rhythm watermark."),
                io.Boolean.Input("include_video", default=False, tooltip="Also return the video with the dubbed audio."),
                io.Combo.Input(
                    "include_subtitles",
                    options=SUBTITLE_MODES,
                    default="srt",
                    tooltip=(
                        "Also return the translated and original subtitles. "
                        "Ignored when custom_subtitle is set, since Ark returns "
                        "no subtitles in that mode."
                    ),
                ),
                io.Int.Input("timeout", default=600, min=30, max=3600, step=10, tooltip="HTTP timeout in seconds."),
            ],
            outputs=[
                io.Audio.Output("audio"),
                io.Video.Output("video", tooltip="The dubbed video, only when include_video is on."),
                io.String.Output("subtitles", tooltip="Translated subtitles, empty when not requested."),
                io.String.Output("subtitles_source", tooltip="Original-language subtitles, empty when not requested."),
                io.Int.Output("duration_ms", tooltip="Dubbed audio duration in milliseconds."),
            ],
        )

    @classmethod
    async def execute(cls, **kwargs) -> io.NodeOutput:
        api_key = config.get_api_key(kwargs["api_key_name"])
        video_ref = _normalize_video(kwargs["video"], 0, REFERENCE_SPEC)
        body = build_dub_body({
            "video": video_ref,
            "target_language": kwargs["target_language"],
            "dialogue_enhancement": kwargs["dialogue_enhancement"],
            "custom_subtitle": kwargs.get("custom_subtitle") or "",
            "glossaries": kwargs.get("glossaries") or "",
            "output_format": kwargs["output_format"],
            "watermark": kwargs["watermark"],
            "include_video": kwargs["include_video"],
            "include_subtitles": kwargs["include_subtitles"],
        })
        LOGGER.info("[ArkSD] dubbing request (target=%s)", kwargs["target_language"])
        response = await audio_client.generate(api_key, body, timeout=float(kwargs["timeout"]))

        audio = audio_utils.decode_audio(await audio_client.download(audio_client.audio_urls(response)[0]["url"]))
        video_url = (response.get("content") or {}).get("video_url")
        if video_url:
            video = VideoFromFile(_io.BytesIO(await audio_client.download(video_url)))
        else:
            video = ExecutionBlocker("include_video is off, so no dubbed video was returned.")
        subtitles = await _download_subtitles(response, "subtitles")
        subtitles_source = await _download_subtitles(response, "subtitles_source")
        duration_ms = int((response.get("usage") or {}).get("duration_ms") or 0)
        return io.NodeOutput(audio, video, subtitles, subtitles_source, duration_ms)
