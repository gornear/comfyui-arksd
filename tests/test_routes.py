import time
from nodes import routes


def test_cache_roundtrip():
    cache = routes.TTLCache(ttl=300)
    cache.put("k", [1, 2])
    assert cache.get("k") == [1, 2]


def test_cache_expires():
    cache = routes.TTLCache(ttl=0.01)
    cache.put("k", [1])
    time.sleep(0.05)
    assert cache.get("k") is None


def test_cache_force_refresh():
    cache = routes.TTLCache(ttl=300)
    cache.put("k", [1])
    cache.invalidate("k")
    assert cache.get("k") is None


def test_load_list_returns_files_for_location(tmp_path, monkeypatch):
    import asyncio
    from nodes import nodes_load, routes

    monkeypatch.setattr(nodes_load.folder_paths, "get_input_directory", lambda: str(tmp_path))
    monkeypatch.delenv("ARKSD_LOAD_ROOTS", raising=False)
    (tmp_path / "refs").mkdir()
    (tmp_path / "refs" / "a.png").write_bytes(b"x")

    class FakeRequest:
        query = {"kind": "image", "location": "refs", "recursive": "1", "max_depth": "3"}

    response = asyncio.run(routes.handle_load_list(FakeRequest()))
    assert response.status == 200
    assert b"a.png" in response.body


def test_load_list_reports_bad_location(tmp_path, monkeypatch):
    import asyncio
    from nodes import nodes_load, routes

    monkeypatch.setattr(nodes_load.folder_paths, "get_input_directory", lambda: str(tmp_path))
    monkeypatch.delenv("ARKSD_LOAD_ROOTS", raising=False)

    class FakeRequest:
        query = {"kind": "image", "location": "nope", "recursive": "1", "max_depth": "3"}

    response = asyncio.run(routes.handle_load_list(FakeRequest()))
    assert response.status == 400


def test_load_view_serves_file(tmp_path, monkeypatch):
    import asyncio
    from nodes import nodes_load, routes

    monkeypatch.setattr(nodes_load.folder_paths, "get_input_directory", lambda: str(tmp_path))
    monkeypatch.delenv("ARKSD_LOAD_ROOTS", raising=False)
    (tmp_path / "refs").mkdir()
    (tmp_path / "refs" / "a.png").write_bytes(b"hello")

    class FakeRequest:
        query = {"location": "refs", "path": "a.png"}

    response = asyncio.run(routes.handle_load_view(FakeRequest()))
    assert response.status == 200
    assert str(response._path) == str(tmp_path / "refs" / "a.png")


def test_load_view_rejects_escape(tmp_path, monkeypatch):
    import asyncio
    from nodes import nodes_load, routes

    monkeypatch.setattr(nodes_load.folder_paths, "get_input_directory", lambda: str(tmp_path))
    monkeypatch.delenv("ARKSD_LOAD_ROOTS", raising=False)
    (tmp_path / "refs").mkdir()
    (tmp_path / "secret.png").write_bytes(b"secret")

    class FakeRequest:
        query = {"location": "refs", "path": "../secret.png"}

    response = asyncio.run(routes.handle_load_view(FakeRequest()))
    assert response.status == 403


def test_load_view_forces_svg_to_download(tmp_path, monkeypatch):
    import asyncio
    from nodes import nodes_load, routes

    monkeypatch.setattr(nodes_load.folder_paths, "get_input_directory", lambda: str(tmp_path))
    monkeypatch.delenv("ARKSD_LOAD_ROOTS", raising=False)
    (tmp_path / "refs").mkdir()
    (tmp_path / "refs" / "x.svg").write_bytes(b"<svg/>")

    class FakeRequest:
        query = {"location": "refs", "path": "x.svg"}
        headers = {}

    response = asyncio.run(routes.handle_load_view(FakeRequest()))
    assert response.status == 200
    assert response.headers["Content-Type"] == "application/octet-stream"
    assert response.headers["Content-Disposition"] == "attachment"


def test_load_stat_returns_size(tmp_path, monkeypatch):
    import asyncio
    from nodes import nodes_load, routes

    monkeypatch.setattr(nodes_load.folder_paths, "get_input_directory", lambda: str(tmp_path))
    monkeypatch.delenv("ARKSD_LOAD_ROOTS", raising=False)
    (tmp_path / "refs").mkdir()
    (tmp_path / "refs" / "a.png").write_bytes(b"hello")

    class FakeRequest:
        query = {"location": "refs", "path": "a.png"}

    response = asyncio.run(routes.handle_load_stat(FakeRequest()))
    assert response.status == 200
    assert b'"size": 5' in response.body
