"""Identity document files: checking, encrypting at rest, and short-lived staff links.

Files are encrypted with Fernet (AES-128-CBC with HMAC-SHA256) under a key derived
from VERIFICATION_ENCRYPTION_KEY, so a copy of the media folder alone reveals
nothing. Images are re-encoded, which also drops location and camera metadata.
"""

import base64
import hashlib
import hmac
import time
import uuid
from dataclasses import dataclass
from functools import lru_cache
from urllib.parse import urlencode

from cryptography.fernet import Fernet, InvalidToken

from app.core.config import get_settings
from app.core.exceptions import ValidationException
from app.modules.auth.security import keyed_hash
from app.modules.profiles.images import decode_image, reencoded_jpeg
from app.modules.verification.models import VerificationDocument

PDF_MAGIC = b"%PDF-"


@dataclass(frozen=True)
class PreparedDocument:
    content_type: str
    data: bytes


def prepare(data: bytes) -> PreparedDocument:
    """A photo (JPEG, PNG or WebP) or a PDF of the document. Refuses anything else."""
    settings = get_settings()
    if not data:
        raise ValidationException("Choose a photo of your document")
    if len(data) > settings.verification_document_max_bytes:
        limit = settings.verification_document_max_bytes // 1_000_000
        raise ValidationException(f"Each file must be smaller than {limit} MB")
    if data.startswith(PDF_MAGIC):
        return PreparedDocument("application/pdf", data)
    try:
        image = decode_image(data)
    except ValidationException as error:
        raise ValidationException("Upload a photo (JPEG, PNG or WebP) or a PDF") from error
    jpeg, _, _ = reencoded_jpeg(image, settings.verification_image_max_dimension)
    return PreparedDocument("image/jpeg", jpeg)


@lru_cache
def _fernet(secret: str) -> Fernet:
    key = hashlib.sha256(f"verification-documents:{secret}".encode()).digest()
    return Fernet(base64.urlsafe_b64encode(key))


def _cipher() -> Fernet:
    return _fernet(get_settings().verification_encryption_key.get_secret_value())


def encrypt(data: bytes) -> bytes:
    return _cipher().encrypt(data)


def decrypt(token: bytes) -> bytes | None:
    """None when the file cannot be read with the configured key."""
    try:
        return _cipher().decrypt(token)
    except InvalidToken:
        return None


def storage_key(document: VerificationDocument) -> str:
    return f"verification/{document.request_id}/{document.id}.bin"


def _signature(document_id: uuid.UUID, viewer_id: uuid.UUID, expires: int) -> str:
    return keyed_hash("verification-document", f"{document_id}:{viewer_id}:{expires}")


def signed_path(document_id: uuid.UUID, viewer_id: uuid.UUID) -> str:
    """A link for one staff member that works for VERIFICATION_URL_TTL_SECONDS."""
    expires = int(time.time()) + get_settings().verification_url_ttl_seconds
    query = urlencode(
        {
            "viewer": str(viewer_id),
            "expires": expires,
            "signature": _signature(document_id, viewer_id, expires),
        }
    )
    return f"/admin/verification/documents/{document_id}?{query}"


def check_signature(
    document_id: uuid.UUID, viewer_id: uuid.UUID, expires: int, signature: str
) -> bool:
    if expires < time.time():
        return False
    return hmac.compare_digest(_signature(document_id, viewer_id, expires), signature)
