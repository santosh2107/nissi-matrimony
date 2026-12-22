"""Private file storage.

Files are never served straight from storage: the API checks who is asking
and streams them, so a storage key alone gives no access.
"""

import logging
import re
from functools import lru_cache
from pathlib import Path
from typing import Protocol

from app.core.config import get_settings

logger = logging.getLogger(__name__)

_KEY = re.compile(r"^[a-z0-9_-]+(/[a-z0-9_.-]+)+$")


class MediaStorage(Protocol):
    def save(self, key: str, data: bytes) -> None: ...

    def read(self, key: str) -> bytes | None: ...

    def delete(self, key: str) -> None: ...


class LocalMediaStorage:
    """Keeps files under a directory that no web server publishes."""

    def __init__(self, root: str) -> None:
        self.root = Path(root).resolve()

    def _path(self, key: str) -> Path:
        if not _KEY.match(key) or ".." in key:
            raise ValueError("Invalid storage key")
        return self.root / key

    def save(self, key: str, data: bytes) -> None:
        path = self._path(key)
        path.parent.mkdir(parents=True, exist_ok=True)
        temporary = path.with_suffix(path.suffix + ".part")
        temporary.write_bytes(data)
        temporary.replace(path)  # Readers never see a half-written file.

    def read(self, key: str) -> bytes | None:
        try:
            return self._path(key).read_bytes()
        except FileNotFoundError:
            return None

    def delete(self, key: str) -> None:
        self._path(key).unlink(missing_ok=True)


@lru_cache
def get_media_storage() -> MediaStorage:
    return LocalMediaStorage(get_settings().media_root)


def delete_quietly(storage: MediaStorage, keys: list[str]) -> None:
    """Remove files whose records are already gone; a failure only leaves an orphan."""
    for key in keys:
        try:
            storage.delete(key)
        except OSError:
            logger.warning("Could not delete stored file %s", key)
