"""Checking, storing and linking chat attachments.

Images are re-encoded as JPEG, which drops metadata such as location.
Documents must be PDFs and are kept as uploaded, after the scanner passes them.
Files are private: links name their viewer, are signed and expire, and the
server checks the viewer may still read the conversation when one is opened.
"""

import hmac
import re
import time
import uuid
from dataclasses import dataclass
from enum import StrEnum
from typing import Protocol
from urllib.parse import urlencode

from app.core.config import get_settings
from app.core.exceptions import ForbiddenException, ValidationException
from app.modules.auth.security import keyed_hash
from app.modules.chat.models import AttachmentKind, MessageAttachment
from app.modules.profiles.images import decode_image, reencoded_jpeg

PDF_MAGIC = b"%PDF-"
THUMBNAIL_SIDE = 400


class Variant(StrEnum):
    FULL = "full"
    THUMBNAIL = "thumbnail"


class AttachmentScanner(Protocol):
    def is_safe(self, data: bytes, content_type: str) -> bool: ...


class NoScanner:
    """Development mock: accepts every file. Config refuses it when deployed."""

    def is_safe(self, data: bytes, content_type: str) -> bool:
        return True


def get_scanner() -> AttachmentScanner:
    if get_settings().chat_attachment_scanner == "disabled":
        raise ForbiddenException("Sending files is not available", code="ATTACHMENTS_DISABLED")
    return NoScanner()


@dataclass(frozen=True)
class Prepared:
    kind: AttachmentKind
    content_type: str
    file_name: str
    files: dict[Variant, bytes]
    width: int | None = None
    height: int | None = None


def _safe_name(name: str | None, extension: str) -> str:
    stem = re.sub(r"[^\w.\- ]+", "", (name or "").rsplit("/", 1)[-1]).strip(" .")
    stem = re.sub(r"\.[A-Za-z0-9]{1,5}$", "", stem)[:100] or "file"
    return f"{stem}.{extension}"


def prepare(data: bytes, file_name: str | None) -> Prepared:
    """Work out what an upload is and make the files to keep. Refuses anything else."""
    if data.startswith(PDF_MAGIC):
        return Prepared(
            kind=AttachmentKind.DOCUMENT,
            content_type="application/pdf",
            file_name=_safe_name(file_name, "pdf"),
            files={Variant.FULL: data},
        )
    try:
        image = decode_image(data)
    except ValidationException as error:
        raise ValidationException("Send a photo (JPEG, PNG or WebP) or a PDF") from error
    full, width, height = reencoded_jpeg(image, get_settings().chat_image_max_dimension)
    thumbnail, _, _ = reencoded_jpeg(image, THUMBNAIL_SIDE)
    return Prepared(
        kind=AttachmentKind.IMAGE,
        content_type="image/jpeg",
        file_name=_safe_name(file_name, "jpg"),
        files={Variant.FULL: full, Variant.THUMBNAIL: thumbnail},
        width=width,
        height=height,
    )


def storage_key(attachment: MessageAttachment, variant: Variant) -> str:
    extension = "pdf" if attachment.kind == AttachmentKind.DOCUMENT else "jpg"
    return f"chat/{attachment.conversation_id}/{attachment.id}-{variant}.{extension}"


def _signature(attachment_id: uuid.UUID, variant: str, viewer_id: uuid.UUID, expires: int) -> str:
    return keyed_hash("chat-attachment", f"{attachment_id}:{variant}:{viewer_id}:{expires}")


def signed_path(attachment_id: uuid.UUID, variant: Variant, viewer_id: uuid.UUID) -> str:
    step = max(get_settings().media_url_ttl_seconds // 2, 1)
    expires = (int(time.time()) // step + 2) * step
    query = urlencode(
        {
            "viewer": str(viewer_id),
            "expires": expires,
            "signature": _signature(attachment_id, variant, viewer_id, expires),
        }
    )
    return f"/attachments/{attachment_id}/{variant}?{query}"


def check_signature(
    attachment_id: uuid.UUID, variant: str, viewer_id: uuid.UUID, expires: int, signature: str
) -> bool:
    if expires < time.time():
        return False
    return hmac.compare_digest(_signature(attachment_id, variant, viewer_id, expires), signature)
