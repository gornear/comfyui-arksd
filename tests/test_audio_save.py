from nodes import audio_save


def test_detect_srt():
    assert audio_save.detect_format("1\n00:00:00,000 --> 00:00:01,000\nhi\n") == "srt"


def test_detect_jsonl():
    assert audio_save.detect_format('{"text": "hi"}\n') == "jsonl"


def test_detect_empty_is_jsonl():
    assert audio_save.detect_format("") == "jsonl"


def test_track_suffix_present():
    assert audio_save.track_suffix({"track_type": "sfx"}) == "-sfx"


def test_track_suffix_absent():
    assert audio_save.track_suffix({}) == ""


def test_save_audio_schema_is_input_list():
    schema = audio_save.ArkSD_SaveAudio.define_schema()
    assert schema.is_input_list is True


def test_save_audio_is_an_output_node():
    """Without this the node is skipped when its output is left unconnected."""
    assert audio_save.ArkSD_SaveAudio.define_schema().is_output_node is True


def test_save_subtitle_is_an_output_node():
    assert audio_save.ArkSD_SaveSubtitle.define_schema().is_output_node is True


def test_save_subtitle_skips_empty_input(tmp_path, monkeypatch):
    """An empty subtitle is a valid no-op, not a workflow-breaking error."""
    monkeypatch.setattr(audio_save, "_output_directory", lambda folder: str(tmp_path))
    result = audio_save.ArkSD_SaveSubtitle.execute("", "subtitle/ComfyUI", "auto", "output")
    assert result.result[0] == ""
    assert list(tmp_path.iterdir()) == []


def test_save_audio_format_is_dynamic_combo():
    from comfy_api.latest import io

    schema = audio_save.ArkSD_SaveAudio.define_schema()
    fmt = next(i for i in schema.inputs if i.id == "format")
    assert isinstance(fmt, io.DynamicCombo.Input)
    keys = [o.key for o in fmt.options]
    assert keys == ["mp3", "flac", "wav", "ogg_opus"]


def test_flac_option_has_no_quality():
    schema = audio_save.ArkSD_SaveAudio.define_schema()
    fmt = next(i for i in schema.inputs if i.id == "format")
    flac = next(o for o in fmt.options if o.key == "flac")
    assert flac.inputs == []


def test_wav_option_has_no_quality():
    schema = audio_save.ArkSD_SaveAudio.define_schema()
    fmt = next(i for i in schema.inputs if i.id == "format")
    wav = next(o for o in fmt.options if o.key == "wav")
    assert wav.inputs == []


def test_mp3_and_opus_have_their_own_quality_options():
    schema = audio_save.ArkSD_SaveAudio.define_schema()
    fmt = next(i for i in schema.inputs if i.id == "format")
    mp3 = next(o for o in fmt.options if o.key == "mp3")
    opus = next(o for o in fmt.options if o.key == "ogg_opus")
    assert mp3.inputs[0].options == ["V0", "128k", "320k"]
    assert opus.inputs[0].options == ["64k", "96k", "128k", "192k", "320k"]


def test_resolve_format_from_dict():
    assert audio_save.resolve_format({"format": "mp3", "quality": "V0"}) == ("mp3", "V0")


def test_resolve_format_from_list_of_dict():
    assert audio_save.resolve_format([{"format": "ogg_opus", "quality": "128k"}]) == ("ogg_opus", "128k")


def test_resolve_format_flac_has_no_quality():
    assert audio_save.resolve_format({"format": "flac"}) == ("flac", None)


def test_resolve_format_unwraps_list_valued_fields():
    """is_input_list wraps the DynamicCombo's inner fields in lists too."""
    assert audio_save.resolve_format({"format": ["mp3"], "quality": ["V0"]}) == ("mp3", "V0")


def test_resolve_format_unwraps_list_of_dict_with_list_fields():
    assert audio_save.resolve_format([{"format": ["ogg_opus"], "quality": ["128k"]}]) == ("ogg_opus", "128k")


def test_encode_wav_is_16_bit_pcm():
    """wav is lossless PCM, so it round-trips the waveform without a codec."""
    import io as _io
    import wave

    import torch

    waveform = torch.zeros(2, 1000)
    payload = audio_save._encode_audio(waveform, 44100, "wav", None)
    with wave.open(_io.BytesIO(payload), "rb") as handle:
        assert handle.getnchannels() == 2
        assert handle.getsampwidth() == 2
        assert handle.getframerate() == 44100
        assert handle.getnframes() == 1000
