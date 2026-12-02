import pytest
from nodes import audio_client
from nodes.client import ArkError


def test_audio_urls_returns_list():
    response = {"content": {"audios": [{"url": "https://x/a.wav", "type": "speaker"}]}}
    assert audio_client.audio_urls(response) == [{"url": "https://x/a.wav", "type": "speaker"}]


def test_audio_urls_raises_when_empty():
    with pytest.raises(ArkError) as exc:
        audio_client.audio_urls({"content": {"audios": []}})
    assert "MissingAudio" in str(exc.value)


def test_audio_urls_raises_when_content_missing():
    with pytest.raises(ArkError):
        audio_client.audio_urls({})


def test_subtitle_urls_absent_returns_empty():
    assert audio_client.subtitle_urls({"content": {}}, "subtitles") == []


def test_subtitle_urls_present():
    response = {"content": {"subtitles": [{"format": "srt", "url": "https://x/a.srt"}]}}
    assert audio_client.subtitle_urls(response, "subtitles")[0]["format"] == "srt"
