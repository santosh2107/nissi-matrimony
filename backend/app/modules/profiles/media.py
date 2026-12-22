"""Short-lived photo links.

A link names its viewer and is signed, so it cannot be altered or reused by
someone else, and the server checks the viewer's access again when it is
opened. Links expire at fixed times, so repeated requests return the same link
and the app can cache the image for a while.
"""

import hmac
import time
import uuid
from enum import StrEnum
from urllib.parse import urlencode

from app.core.config import get_settings
from app.modules.auth.security import keyed_hash
from app.modules.profiles.models import ProfilePhoto


class PhotoVariant(StrEnum):
    FULL = "full"
    THUMBNAIL = "thumbnail"


def storage_key(photo: ProfilePhoto, variant: PhotoVariant) -> str:
    return f"profiles/{photo.profile_id}/{photo.id}-{variant}.jpg"


def all_storage_keys(photo: ProfilePhoto) -> list[str]:
    return [storage_key(photo, variant) for variant in PhotoVariant]


def _signature(photo_id: uuid.UUID, variant: str, viewer_id: uuid.UUID, expires: int) -> str:
    return keyed_hash("media", f"{photo_id}:{variant}:{viewer_id}:{expires}")


def signed_path(photo_id: uuid.UUID, variant: PhotoVariant, viewer_id: uuid.UUID) -> str:
    """A link relative to the API base URL, valid for half to all of the TTL."""
    step = max(get_settings().media_url_ttl_seconds // 2, 1)
    expires = (int(time.time()) // step + 2) * step
    query = urlencode(
        {
            "viewer": str(viewer_id),
            "expires": expires,
            "signature": _signature(photo_id, variant, viewer_id, expires),
        }
    )
    return f"/media/photos/{photo_id}/{variant}?{query}"


def check_signature(
    photo_id: uuid.UUID, variant: str, viewer_id: uuid.UUID, expires: int, signature: str
) -> bool:
    if expires < time.time():
        return False
    expected = _signature(photo_id, variant, viewer_id, expires)
    return hmac.compare_digest(expected, signature)
