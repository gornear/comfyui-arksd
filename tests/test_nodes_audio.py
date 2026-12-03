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


def test_ogg_opus_forces_48000_sample_rate():
    body = nodes_audio.build_audio_body(_params(output_format="ogg_opus", sample_rate="44100"))
    assert body["audio_config"]["sample_rate"] == 48000


def test_non_opus_keeps_the_chosen_sample_rate():
    body = nodes_audio.build_audio_body(_params(output_format="mp3", sample_rate="16000"))
    assert body["audio_config"]["sample_rate"] == 16000


def test_audio_output_format_is_dynamic_combo():
    schema = nodes_audio.ArkSD_Audio.define_schema()
    fmt = next(i for i in schema.inputs if i.id == "output_format")
    assert isinstance(fmt, io.DynamicCombo.Input)
    assert [o.key for o in fmt.options] == ["wav", "mp3", "ogg_opus"]


def test_pcm_is_not_offered():
    """Raw PCM has no container header, so av cannot decode it."""
    assert "pcm" not in nodes_audio.OUTPUT_FORMATS


def test_ogg_opus_option_only_offers_48000():
    schema = nodes_audio.ArkSD_Audio.define_schema()
    fmt = next(i for i in schema.inputs if i.id == "output_format")
    opus = next(o for o in fmt.options if o.key == "ogg_opus")
    rate = next(i for i in opus.inputs if i.id == "sample_rate")
    assert rate.options == ["48000"]


def test_non_opus_options_offer_every_rate():
    schema = nodes_audio.ArkSD_Audio.define_schema()
    fmt = next(i for i in schema.inputs if i.id == "output_format")
    wav = next(o for o in fmt.options if o.key == "wav")
    rate = next(i for i in wav.inputs if i.id == "sample_rate")
    assert rate.options == nodes_audio.SAMPLE_RATES


def test_resolve_output_format_from_dict():
    assert nodes_audio.resolve_output_format({"output_format": "mp3", "sample_rate": "16000"}) == ("mp3", "16000")


def test_resolve_output_format_from_list():
    assert nodes_audio.resolve_output_format([{"output_format": "ogg_opus", "sample_rate": "48000"}]) == ("ogg_opus", "48000")


def test_include_list_modes():
    assert nodes_audio.include_list("none") == []
    assert nodes_audio.include_list("srt") == ["subtitles.srt"]
    assert nodes_audio.include_list("both") == ["subtitles.srt", "subtitles.jsonl"]


def test_schema_audio_output_is_single():
    schema = nodes_audio.ArkSD_Audio.define_schema()
    out = next(o for o in schema.outputs if o.id == "audio")
    assert out.is_output_list is False


def test_separate_body_has_no_audio_config():
    body = nodes_audio.build_separate_body({
        "prompt": "split", "audio": "https://x/a.mp3",
        "output_format": "wav", "sample_rate": "44100", "watermark": False,
    })
    assert "audio_config" not in body
    assert body["content"][1]["role"] == "separate_audio"


def test_track_info_text():
    audios = [
        {"type": "speaker", "description": "male voice"},
        {"type": "bgm", "description": "piano"},
    ]
    assert nodes_audio.track_info_text(audios) == "1. speaker - male voice\n2. bgm - piano"


def test_separate_schema_audio_output_is_list():
    schema = nodes_audio.ArkSD_AudioSeparate.define_schema()
    out = next(o for o in schema.outputs if o.id == "audio")
    assert out.is_output_list is True


def test_separate_schema_has_no_sample_rate():
    schema = nodes_audio.ArkSD_AudioSeparate.define_schema()
    assert all(i.id != "sample_rate" for i in schema.inputs)


def test_dub_body_has_video_and_no_text():
    body = nodes_audio.build_dub_body({
        "video": "https://x/v.mp4", "target_language": "en",
        "dialogue_enhancement": "off", "custom_subtitle": "", "glossaries": "",
        "output_format": "wav", "watermark": False,
        "include_video": False, "include_subtitles": "none",
    })
    assert body["content"] == [
        {"type": "video_url", "video_url": {"url": "https://x/v.mp4"}, "role": "dubbing_video"}
    ]
    assert body["dubbing_config"]["target_language"] == "en"


def test_dub_body_custom_subtitle_and_glossaries_conflict():
    with pytest.raises(ValueError):
        nodes_audio.build_dub_body({
            "video": "https://x/v.mp4", "target_language": "en",
            "dialogue_enhancement": "off",
            "custom_subtitle": "https://x/s.srt", "glossaries": "a=b",
            "output_format": "wav", "watermark": False,
            "include_video": False, "include_subtitles": "none",
        })


def test_dub_body_glossaries_parsed():
    body = nodes_audio.build_dub_body({
        "video": "https://x/v.mp4", "target_language": "en",
        "dialogue_enhancement": "off", "custom_subtitle": "",
        "glossaries": "火山方舟=ModelArk\n热词",
        "output_format": "wav", "watermark": False,
        "include_video": False, "include_subtitles": "none",
    })
    assert body["dubbing_config"]["glossaries"] == [
        {"source": "火山方舟", "target": "ModelArk"},
        {"source": "热词"},
    ]


def test_dub_body_has_no_audio_config():
    body = nodes_audio.build_dub_body({
        "video": "https://x/v.mp4", "target_language": "en",
        "dialogue_enhancement": "off", "custom_subtitle": "", "glossaries": "",
        "output_format": "wav", "watermark": False,
        "include_video": False, "include_subtitles": "none",
    })
    assert "audio_config" not in body


def test_dub_body_requests_source_subtitles_too():
    """subtitles_source is a separate include entry from subtitles."""
    body = nodes_audio.build_dub_body({
        "video": "https://x/v.mp4", "target_language": "en",
        "dialogue_enhancement": "off", "custom_subtitle": "", "glossaries": "",
        "output_format": "wav", "watermark": False,
        "include_video": False, "include_subtitles": "srt",
    })
    assert "subtitles.srt" in body["include"]
    assert "subtitles_source.srt" in body["include"]


def test_dub_body_jsonl_requests_source_jsonl():
    body = nodes_audio.build_dub_body({
        "video": "https://x/v.mp4", "target_language": "en",
        "dialogue_enhancement": "off", "custom_subtitle": "", "glossaries": "",
        "output_format": "wav", "watermark": False,
        "include_video": False, "include_subtitles": "jsonl",
    })
    assert "subtitles.jsonl" in body["include"]
    assert "subtitles_source.jsonl" in body["include"]


def test_dub_body_include_video():
    body = nodes_audio.build_dub_body({
        "video": "https://x/v.mp4", "target_language": "en",
        "dialogue_enhancement": "off", "custom_subtitle": "", "glossaries": "",
        "output_format": "wav", "watermark": False,
        "include_video": True, "include_subtitles": "srt",
    })
    assert "video_url" in body["include"]
    assert "subtitles.srt" in body["include"]


def test_dub_defaults_to_requesting_subtitles():
    """The node has subtitle outputs, so it should ask for them by default."""
    schema = nodes_audio.ArkSD_AudioDub.define_schema()
    subs = next(i for i in schema.inputs if i.id == "include_subtitles")
    assert subs.default == "srt"


def test_all_audio_nodes_importable():
    from nodes.nodes_audio import ArkSD_Audio, ArkSD_AudioSeparate, ArkSD_AudioDub
    from nodes.audio_save import ArkSD_SaveAudio, ArkSD_SaveSubtitle
    assert ArkSD_Audio.define_schema().node_id == "ArkSD_Audio"
    assert ArkSD_AudioSeparate.define_schema().node_id == "ArkSD_AudioSeparate"
    assert ArkSD_AudioDub.define_schema().node_id == "ArkSD_AudioDub"
    assert ArkSD_SaveAudio.define_schema().node_id == "ArkSD_SaveAudio"
    assert ArkSD_SaveSubtitle.define_schema().node_id == "ArkSD_SaveSubtitle"
