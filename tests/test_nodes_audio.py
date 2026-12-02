import pytest
from comfy_api.latest import io
from nodes import nodes_audio


def _params(**over):
    base = {
        "task_type": "text", "prompt": "hello", "audios": [], "image": None,
        "video": None, "output_format": "wav", "sample_rate": "44100",
        "speech_rate": 0, "loudness_rate": 0, "pitch_rate": 0,
        "watermark": False, "include_subtitles": "none",
    }
    base.update(over)
    return base


def test_text_body_has_only_text():
    body = nodes_audio.build_audio_body(_params())
    assert body["model"] == "doubao-seed-audio-1-5-261128"
    assert body["content"] == [{"type": "text", "text": "hello"}]
    assert "audio_config" in body


def test_reference_body_roles():
    body = nodes_audio.build_audio_body(_params(
        task_type="reference", audios=["https://x/a.mp3"], image="https://x/i.png",
    ))
    roles = [c.get("role") for c in body["content"]]
    assert "reference_audio" in roles
    assert "reference_image" in roles


def test_include_list_modes():
    assert nodes_audio.include_list("none") == []
    assert nodes_audio.include_list("srt") == ["subtitles.srt"]
    assert nodes_audio.include_list("both") == ["subtitles.srt", "subtitles.jsonl"]


def test_schema_audio_output_is_single():
    schema = nodes_audio.ArkSD_Audio.define_schema()
    out = next(o for o in schema.outputs if o.id == "audio")
    assert out.is_output_list is False
