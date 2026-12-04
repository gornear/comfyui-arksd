"""List files under a chosen folder for the ArkSD Load nodes.

The official Load nodes only see the root of ``input/``. These helpers walk a
chosen folder, gated by the ``ARKSD_LOAD_ROOTS`` allowlist, and return paths
relative to that folder.
"""

import os

import folder_paths


def allowed_roots() -> list[str]:
    """Absolute roots a location may point at."""
    configured = os.environ.get("ARKSD_LOAD_ROOTS")
    if configured:
        return [os.path.abspath(part) for part in configured.split(os.pathsep) if part]
    return [folder_paths.get_input_directory()]


def resolve_location(location: str) -> str:
    """Absolute folder for location, raising ValueError when outside every allowed root."""
    input_dir = folder_paths.get_input_directory()
    if not location:
        target = input_dir
    elif os.path.isabs(location):
        target = location
    else:
        target = os.path.join(input_dir, location)
    target = os.path.abspath(target)
    if not any(folder_paths.is_within_directory(root, target) for root in allowed_roots()):
        raise ValueError(f"Location {location!r} is outside the allowed roots")
    return target


def list_files(location: str, recursive: bool, max_depth: int, content_types: list[str]) -> list[str]:
    """Sorted paths relative to location for matching files under it."""
    base = resolve_location(location)
    if not os.path.isdir(base):
        raise ValueError(f"Location does not exist: {location!r}")

    candidates: list[str] = []
    if recursive:
        for root, dirs, files in os.walk(base, onerror=lambda _: None):
            depth = len(os.path.relpath(root, base).split(os.sep)) if root != base else 0
            if depth >= max_depth:
                dirs[:] = []
            dirs[:] = [d for d in dirs if not d.startswith(".")]
            for name in files:
                if not name.startswith("."):
                    candidates.append(os.path.join(root, name))
    else:
        for name in os.listdir(base):
            path = os.path.join(base, name)
            if not name.startswith(".") and os.path.isfile(path):
                candidates.append(path)

    names = [os.path.relpath(path, base).replace(os.sep, "/") for path in candidates]
    kept = set(folder_paths.filter_files_content_types(names, content_types))
    return sorted(name for name in names if name in kept)
