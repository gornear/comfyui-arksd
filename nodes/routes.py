"""HTTP routes that back the frontend extensions.

The asset picker and the task list are DOM widgets driven by JavaScript, so
they need data the node schema cannot carry. These routes serve that data.

Security notes:

* Routes never return an API key or an AK/SK. Only ``customName`` values and
  business data leave the process.
* Routes are served by ComfyUI's own aiohttp server on its normal local port.
"""

import logging
import mimetypes
import os
import time

import folder_paths
from aiohttp import web

from . import asset_client, client, config
from .constants import ASSET_CACHE_TTL
from .nodes_load import list_files, resolve_location

LOGGER = logging.getLogger("arksd")

# Content types the Load nodes list, keyed by the node's kind.
KIND_CONTENT_TYPES = {
    "image": ["image"],
    "audio": ["audio", "video"],
    "video": ["video"],
}


class TTLCache:
    """A tiny time-based cache for asset listings."""

    def __init__(self, ttl: float = ASSET_CACHE_TTL):
        self.ttl = ttl
        self._store: dict[str, tuple[float, object]] = {}

    def get(self, key: str):
        entry = self._store.get(key)
        if entry is None:
            return None
        stored_at, value = entry
        if time.monotonic() - stored_at > self.ttl:
            del self._store[key]
            return None
        return value

    def put(self, key: str, value) -> None:
        self._store[key] = (time.monotonic(), value)

    def invalidate(self, key: str) -> None:
        self._store.pop(key, None)


ASSET_CACHE = TTLCache()


def _error(message: str, status: int = 400) -> web.Response:
    return web.json_response({"error": message}, status=status)


def _int_param(source: dict, name: str, default: int) -> int:
    """Read an int from a query dict, falling back on anything unparseable."""
    try:
        return int(source.get(name, default))
    except (TypeError, ValueError):
        return default


def _asset_key(ak_sk_name: str, group_type: str, group_id: str, asset_type: str, project: str) -> str:
    return f"{ak_sk_name}|{group_type}|{group_id}|{asset_type}|{project}"


def _slim_asset(item: dict) -> dict:
    """Keep only the fields the frontend needs."""
    return {
        "id": item.get("Id", ""),
        "name": item.get("Name", ""),
        "type": item.get("AssetType", ""),
        "url": item.get("URL", ""),
        "group_id": item.get("GroupId", ""),
        "status": item.get("Status", ""),
    }


async def handle_config(request: web.Request) -> web.Response:
    return web.json_response(
        {
            "api_keys": config.list_api_key_names(),
            "ak_sk": config.list_ak_sk_names(),
        }
    )


async def handle_models(request: web.Request) -> web.Response:
    """Return the Ark model catalog for the model picker."""
    api_key_name = request.query.get("api_key_name", "")
    refresh = request.query.get("refresh", "0") == "1"
    key = f"models|{api_key_name}"
    if refresh:
        ASSET_CACHE.invalidate(key)
    cached = ASSET_CACHE.get(key)
    if cached is not None:
        return web.json_response({"items": cached})
    try:
        api_key = config.get_api_key(api_key_name)
        models = await client.list_models(api_key)
    except (config.ConfigError, client.ArkError) as exc:
        return _error(str(exc))
    ASSET_CACHE.put(key, models)
    return web.json_response({"items": models})


async def handle_assets(request: web.Request) -> web.Response:
    ak_sk_name = request.query.get("ak_sk_name", "")
    group_type = request.query.get("group_type", "AIGC")
    group_id = request.query.get("group_id", "")
    asset_type = request.query.get("asset_type", "Image")
    project_name = request.query.get("project_name", "")
    refresh = request.query.get("refresh", "0") == "1"

    key = _asset_key(ak_sk_name, group_type, group_id, asset_type, project_name)
    if refresh:
        ASSET_CACHE.invalidate(key)
    cached = ASSET_CACHE.get(key)
    if cached is not None:
        return web.json_response({"items": cached})

    try:
        creds = config.get_ak_sk(ak_sk_name)
        items = await asset_client.list_assets(
            creds,
            group_type=group_type,
            group_id=group_id or None,
            asset_type=asset_type,
            project_name=project_name or None,
        )
    except (config.ConfigError, client.ArkError) as exc:
        return _error(str(exc))

    slim = [_slim_asset(item) for item in items]
    ASSET_CACHE.put(key, slim)
    return web.json_response({"items": slim})


async def handle_asset_groups(request: web.Request) -> web.Response:
    ak_sk_name = request.query.get("ak_sk_name", "")
    group_type = request.query.get("group_type", "AIGC")
    project_name = request.query.get("project_name", "")
    try:
        creds = config.get_ak_sk(ak_sk_name)
        groups = await asset_client.list_asset_groups(
            creds, group_type=group_type, project_name=project_name or None
        )
    except (config.ConfigError, client.ArkError) as exc:
        return _error(str(exc))
    return web.json_response(
        {
            "items": [
                {
                    "id": group.get("Id", ""),
                    "name": group.get("Name", ""),
                    "type": group.get("GroupType", ""),
                }
                for group in groups
            ]
        }
    )


async def handle_tasks(request: web.Request) -> web.Response:
    api_key_name = request.query.get("api_key_name", "")
    status = request.query.get("status", "all")
    page_num = _int_param(request.query, "page_num", 1)
    page_size = _int_param(request.query, "page_size", 20)
    try:
        api_key = config.get_api_key(api_key_name)
        payload = await client.list_tasks(
            api_key, status=status, page_num=page_num, page_size=page_size
        )
    except (config.ConfigError, client.ArkError) as exc:
        return _error(str(exc))
    return web.json_response(
        {"items": payload.get("items") or [], "total": payload.get("total", 0)}
    )


async def handle_load_list(request: web.Request) -> web.Response:
    """List files under a folder for the ArkSD Load nodes."""
    kind = request.query.get("kind", "image")
    content_types = KIND_CONTENT_TYPES.get(kind)
    if content_types is None:
        return _error(f"Unknown kind: {kind!r}")
    location = request.query.get("location", "")
    recursive = request.query.get("recursive", "1") == "1"
    max_depth = _int_param(request.query, "max_depth", 3)
    try:
        items = list_files(location, recursive, max_depth, content_types)
    except ValueError as exc:
        return _error(str(exc))
    return web.json_response({"items": items})


async def handle_load_view(request: web.Request) -> web.Response:
    """Serve one file from a folder the Load nodes listed."""
    location = request.query.get("location", "")
    path = request.query.get("path", "")
    try:
        base = resolve_location(location)
    except ValueError as exc:
        return _error(str(exc), 403)
    target = os.path.abspath(os.path.join(base, path))
    if not folder_paths.is_within_directory(base, target):
        return _error("Invalid path", 403)
    if not os.path.isfile(target):
        return _error("File not found", 404)

    # A file in an allowed root is user-controlled content. Force a dangerous
    # type (html, svg, xml) to download unless the browser is loading it as an
    # image, the same guard the core /view endpoint uses.
    content_type, _ = mimetypes.guess_type(target)
    headers = {"X-Content-Type-Options": "nosniff"}
    if folder_paths.is_dangerous_content_type(content_type):
        headers["Vary"] = "Sec-Fetch-Dest"
        headers["Cache-Control"] = "no-store"
        if not folder_paths.renders_safely_as_image(content_type, request.headers.get("Sec-Fetch-Dest")):
            content_type = "application/octet-stream"
            headers["Content-Disposition"] = "attachment"
    if content_type:
        headers["Content-Type"] = content_type
    return web.FileResponse(target, headers=headers)


async def handle_load_stat(request: web.Request) -> web.Response:
    """Return the byte size of one file the Load nodes listed."""
    location = request.query.get("location", "")
    path = request.query.get("path", "")
    try:
        base = resolve_location(location)
    except ValueError as exc:
        return _error(str(exc), 403)
    target = os.path.abspath(os.path.join(base, path))
    if not folder_paths.is_within_directory(base, target):
        return _error("Invalid path", 403)
    if not os.path.isfile(target):
        return _error("File not found", 404)
    return web.json_response({"size": os.path.getsize(target)})


async def handle_load_pick(request: web.Request) -> web.Response:
    """Open a native folder picker on the server host."""
    import asyncio

    from .folder_picker import pick_folder

    location = request.query.get("location", "")
    try:
        initial = resolve_location(location)
    except ValueError:
        initial = ""
    try:
        # The picker blocks until the user closes it, so keep it off the event loop.
        path = await asyncio.to_thread(pick_folder, initial)
    except Exception as exc:
        return _error(str(exc))
    return web.json_response({"path": path})


async def handle_cancel(request: web.Request) -> web.Response:
    task_id = request.match_info.get("task_id", "")
    api_key_name = request.query.get("api_key_name", "")
    try:
        api_key = config.get_api_key(api_key_name)
        await client.cancel_task(api_key, task_id)
    except (config.ConfigError, client.ArkError) as exc:
        return _error(str(exc))
    return web.json_response({"cancelled": True})


def register_routes() -> None:
    """Attach the routes to ComfyUI's aiohttp server."""
    from server import PromptServer

    routes = PromptServer.instance.routes  # noqa: F841 - fails fast if no server
    routes.get("/arksd/config")(handle_config)
    routes.get("/arksd/models")(handle_models)
    routes.get("/arksd/assets")(handle_assets)
    routes.get("/arksd/asset_groups")(handle_asset_groups)
    routes.get("/arksd/tasks")(handle_tasks)
    routes.get("/arksd/load/list")(handle_load_list)
    routes.get("/arksd/load/view")(handle_load_view)
    routes.get("/arksd/load/stat")(handle_load_stat)
    routes.get("/arksd/load/pick")(handle_load_pick)
    routes.post("/arksd/tasks/{task_id}/cancel")(handle_cancel)
    LOGGER.info("[ArkSD] registered HTTP routes")
