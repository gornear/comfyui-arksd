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
    fmt = next(i for i in schema.inputs if i.id == "format")
    assert fmt.default == "mp3"
    quality = next(i for i in schema.inputs if i.id == "quality")
    assert quality.default == "V0"
