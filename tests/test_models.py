"""Model catalog lookup for the ArkSD LLM model picker."""

import asyncio
from unittest.mock import patch

from nodes import client


def _payload(*models):
    return {"data": list(models)}


def test_list_models_drops_retired_and_retiring_entries():
    """A model on its way out is not worth offering: it will fail soon anyway."""
    payload = _payload(
        {"id": "live-model", "name": "live", "status": None, "domain": "LLM"},
        {"id": "dead-model", "name": "dead", "status": "Shutdown", "domain": "LLM"},
        {"id": "retiring-model", "name": "retiring", "status": "Retiring", "domain": "LLM"},
    )
    with patch.object(client, "_request", return_value=payload):
        models = asyncio.run(client.list_models("k"))

    assert [m["id"] for m in models] == ["live-model"]


def test_list_models_sorts_by_domain():
    payload = _payload(
        {"id": "b", "name": "b", "status": None, "domain": "VLM"},
        {"id": "a", "name": "a", "status": None, "domain": "LLM"},
    )
    with patch.object(client, "_request", return_value=payload):
        models = asyncio.run(client.list_models("k"))

    assert [m["domain"] for m in models] == ["LLM", "VLM"]


def test_list_models_drops_non_chat_domains():
    """The node returns text, so generation and embedding models are useless."""
    payload = _payload(
        {"id": "chat", "name": "chat", "status": None, "domain": "LLM"},
        {"id": "vision", "name": "vision", "status": None, "domain": "VLM"},
        {"id": "video", "name": "video", "status": None, "domain": "VideoGeneration"},
        {"id": "image", "name": "image", "status": None, "domain": "ImageGeneration"},
        {"id": "audio", "name": "audio", "status": None, "domain": "AudioGeneration"},
        {"id": "embed", "name": "embed", "status": None, "domain": "Embedding"},
    )
    with patch.object(client, "_request", return_value=payload):
        models = asyncio.run(client.list_models("k"))

    assert [m["id"] for m in models] == ["chat", "vision"]


def test_list_models_tolerates_missing_fields():
    payload = _payload({"id": "x", "domain": "LLM"})
    with patch.object(client, "_request", return_value=payload):
        models = asyncio.run(client.list_models("k"))

    assert models == [{"id": "x", "name": "x", "status": "", "domain": "LLM"}]


def test_list_models_empty_payload():
    with patch.object(client, "_request", return_value={}):
        assert asyncio.run(client.list_models("k")) == []
