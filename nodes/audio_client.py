"""Synchronous client for the Ark audio generation API.

Seed Audio 1.5 is served by the same Content Generation API as the video
models, but through the synchronous ``POST /contents/generations`` endpoint
instead of the async task endpoints in ``client.py``. The response carries the
result URLs directly, so there is no task id to poll.

Result URLs expire after 24 hours and allow at most 100 downloads, so callers
must download every artifact in the same execution that produced it.
"""

import logging

import httpx

from .client import BASE_URL, REQUEST_TIMEOUT, ArkError, _headers

LOGGER = logging.getLogger("arksd")

GENERATIONS_PATH = "/contents/generations"

# Result downloads can be large (a 6 minute WAV), so the read timeout is longer
# than the request timeout used for the generation call itself.
DOWNLOAD_TIMEOUT = httpx.Timeout(connect=10.0, read=300.0, write=60.0, pool=10.0)


async def generate(api_key: str, body: dict, timeout: float | None = None) -> dict:
    """Submit a synchronous audio generation request and return the response.

    ``timeout`` bounds the whole request. Audio generation is synchronous and
    can take minutes for a long clip, so the caller passes its own limit; the
    default only covers a quick request.
    """
    url = f"{BASE_URL}{GENERATIONS_PATH}"
    request_timeout = REQUEST_TIMEOUT if timeout is None else httpx.Timeout(connect=10.0, read=timeout, write=60.0, pool=10.0)
    async with httpx.AsyncClient(timeout=request_timeout) as http:
        try:
            response = await http.post(url, headers=_headers(api_key), json=body)
        except httpx.HTTPError as exc:
            raise ArkError("NetworkError", f"POST {url} failed: {exc}") from exc
    if response.status_code >= 400:
        try:
            payload = response.json()
        except ValueError:
            payload = {"error": {"code": f"HTTP{response.status_code}", "message": response.text}}
        raise ArkError.from_response(response.status_code, payload)
    payload = response.json()
    LOGGER.info("[ArkSD] audio request %s finished (model=%s)", payload.get("id"), body.get("model"))
    return payload


async def download(url: str) -> bytes:
    """Download a generated audio, video, or subtitle artifact into memory."""
    async with httpx.AsyncClient(timeout=DOWNLOAD_TIMEOUT) as http:
        try:
            response = await http.get(url)
        except httpx.HTTPError as exc:
            raise ArkError("DownloadError", f"Could not download {url}: {exc}") from exc
    if response.status_code >= 400:
        raise ArkError("DownloadError", f"Download {url} returned HTTP {response.status_code}")
    return response.content


def audio_urls(response: dict) -> list[dict]:
    """Return the ``content.audios`` entries, raising when there are none.

    Each entry has ``url`` and, for separation tasks, ``type`` and
    ``description``.
    """
    audios = (response.get("content") or {}).get("audios") or []
    if not audios:
        raise ArkError(
            "MissingAudio",
            f"The response contained no audio: {response}",
        )
    return audios


def subtitle_urls(response: dict, key: str) -> list[dict]:
    """Return the ``content.<key>`` subtitle entries, or an empty list."""
    return (response.get("content") or {}).get(key) or []
