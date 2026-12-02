from nodes import audio_save


def test_detect_srt():
    assert audio_save.detect_format("1\n00:00:00,000 --> 00:00:01,000\nhi\n") == "srt"


def test_detect_jsonl():
    assert audio_save.detect_format('{"text": "hi"}\n') == "jsonl"


def test_detect_empty_is_jsonl():
    assert audio_save.detect_format("") == "jsonl"
