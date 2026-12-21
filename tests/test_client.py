import pytest
from nodes import client


def test_build_content_text_only():
    content = client.build_content("a cat", [], [], [])
    assert content == [{"type": "text", "text": "a cat"}]


def test_build_content_roles():
    content = client.build_content(
        "p",
        ["data:image/png;base64,AAA"],
        ["asset://asset-1"],
        ["https://x/a.mp3"],
    )
    assert content[1] == {"type": "image_url", "image_url": {"url": "data:image/png;base64,AAA"}, "role": "reference_image"}
    assert content[2] == {"type": "video_url", "video_url": {"url": "asset://asset-1"}, "role": "reference_video"}
    assert content[3] == {"type": "audio_url", "audio_url": {"url": "https://x/a.mp3"}, "role": "reference_audio"}


def test_build_content_omits_empty_prompt():
    content = client.build_content("", ["data:image/png;base64,AAA"], [], [])
    assert content[0]["type"] == "image_url"


def test_ark_error_from_response():
    err = client.ArkError.from_response(400, {"error": {"code": "ModelNotOpen", "message": "not open"}})
    assert err.code == "ModelNotOpen"
    assert "doubao-seedance" in err.hint or "console" in err.hint


def test_invalid_parameter_carries_no_model_open_hint():
    payload = {"error": {"code": "InvalidParameter", "message": "content is not valid"}}
    error = client.ArkError.from_response(400, payload)
    assert error.hint == ""
    assert "Model Square" not in str(error)


def test_model_not_open_still_carries_the_hint():
    payload = {"error": {"code": "ModelNotOpen", "message": "not opened"}}
    error = client.ArkError.from_response(403, payload)
    assert "Model Square" in error.hint


# ------------------------------------------------- wait_for_task retry


def _run_wait(monkeypatch, get_task, **kwargs):
    import asyncio
    from nodes import client

    monkeypatch.setattr(client, "get_task", get_task)
    monkeypatch.setattr(client.asyncio, "sleep", _no_sleep)
    return asyncio.run(client.wait_for_task("k", "cgt-1", **kwargs))


async def _no_sleep(_seconds):
    return None


def test_wait_for_task_retries_transient_errors(monkeypatch):
    from nodes import client

    calls = {"n": 0}

    async def flaky(api_key, task_id):
        calls["n"] += 1
        if calls["n"] < 3:
            raise client.ArkError("NetworkError", "boom")
        return {"status": "succeeded", "content": {"video_url": "u"}}

    task = _run_wait(monkeypatch, flaky, timeout=60, poll_interval=1.0)
    assert task["status"] == "succeeded"
    assert calls["n"] == 3


def test_wait_for_task_gives_up_after_max_retries(monkeypatch):
    from nodes import client

    calls = {"n": 0}

    async def always_fail(api_key, task_id):
        calls["n"] += 1
        raise client.ArkError("NetworkError", "boom")

    with pytest.raises(client.ArkError):
        _run_wait(monkeypatch, always_fail, timeout=60, poll_interval=1.0)
    assert calls["n"] == client.MAX_POLL_RETRIES + 1


def test_wait_for_task_retry_counter_resets_after_success(monkeypatch):
    from nodes import client

    calls = {"n": 0}

    async def flaky(api_key, task_id):
        calls["n"] += 1
        # Fail twice, succeed once (running), fail twice, then succeed.
        if calls["n"] in (1, 2, 4, 5):
            raise client.ArkError("NetworkError", "boom")
        if calls["n"] == 3:
            return {"status": "running"}
        return {"status": "succeeded", "content": {"video_url": "u"}}

    task = _run_wait(monkeypatch, flaky, timeout=60, poll_interval=1.0)
    assert task["status"] == "succeeded"
    assert calls["n"] == 6


def test_wait_for_task_returns_running_task_at_timeout(monkeypatch):
    """A task still running at the timeout is not an error."""
    from nodes import client

    async def still_running(api_key, task_id):
        return {"status": "running"}

    task = _run_wait(monkeypatch, still_running, timeout=3, poll_interval=1.0)
    assert task["status"] == "running"


def test_wait_for_task_timeout_uses_wall_clock(monkeypatch):
    """Elapsed time is measured, not summed from poll intervals."""
    from nodes import client

    clock = {"now": 0.0}

    def fake_monotonic():
        return clock["now"]

    async def still_running(api_key, task_id):
        # Each poll advances the wall clock by 10s.
        clock["now"] += 10.0
        return {"status": "running"}

    monkeypatch.setattr(client.time, "monotonic", fake_monotonic)
    task = _run_wait(monkeypatch, still_running, timeout=25, poll_interval=1.0)
    assert task["status"] == "running"
    # 10s per poll: the third poll crosses the 25s timeout.
    assert clock["now"] == 30.0
