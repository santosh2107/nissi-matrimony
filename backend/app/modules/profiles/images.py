from dataclasses import dataclass
from io import BytesIO

from PIL import Image, ImageOps, UnidentifiedImageError

from app.core.config import get_settings
from app.core.exceptions import ValidationException

ALLOWED_FORMATS = frozenset({"JPEG", "PNG", "WEBP"})
# Larger images are refused before decoding, so a small file cannot expand
# into gigabytes of memory.
MAX_PIXELS = 40_000_000


@dataclass(frozen=True)
class ProcessedPhoto:
    full: bytes
    thumbnail: bytes
    width: int
    height: int


def process_photo(data: bytes) -> ProcessedPhoto:
    """Check an upload is a real photo, then re-encode it.

    Re-encoding drops everything but the pixels, including EXIF data such as
    the GPS position where the photo was taken.
    """
    settings = get_settings()
    image = decode_image(data)
    if min(image.size) < settings.photo_min_dimension:
        raise ValidationException(
            f"The photo must be at least {settings.photo_min_dimension} pixels wide and high"
        )

    image = _flatten(image)
    full = _resized(image, settings.photo_max_dimension)
    return ProcessedPhoto(
        full=_jpeg(full),
        thumbnail=_jpeg(_resized(image, settings.photo_thumbnail_dimension)),
        width=full.width,
        height=full.height,
    )


def decode_image(data: bytes) -> Image.Image:
    """Open an upload as a JPEG, PNG or WebP image, upright, refusing anything else."""
    unsupported = ValidationException("Upload a JPEG, PNG or WebP photo")
    try:
        image = Image.open(BytesIO(data))
        if image.format not in ALLOWED_FORMATS:
            raise unsupported
        if image.width * image.height > MAX_PIXELS:
            raise ValidationException("The photo is too large")
        image.load()
        return ImageOps.exif_transpose(image)
    except (UnidentifiedImageError, OSError, ValueError, Image.DecompressionBombError) as exc:
        raise unsupported from exc


def reencoded_jpeg(image: Image.Image, longest_side: int) -> tuple[bytes, int, int]:
    """The image as a JPEG with no metadata, no larger than `longest_side`."""
    resized = _resized(_flatten(image), longest_side)
    return _jpeg(resized), resized.width, resized.height


def _flatten(image: Image.Image) -> Image.Image:
    """Put transparent images on white; JPEG has no transparency."""
    if image.mode in ("RGBA", "LA") or "transparency" in image.info:
        rgba = image.convert("RGBA")
        background = Image.new("RGB", rgba.size, "white")
        background.paste(rgba, mask=rgba.getchannel("A"))
        return background
    return image.convert("RGB")


def _resized(image: Image.Image, longest_side: int) -> Image.Image:
    copy = image.copy()
    copy.thumbnail((longest_side, longest_side), Image.Resampling.LANCZOS)
    return copy


def _jpeg(image: Image.Image) -> bytes:
    output = BytesIO()
    image.save(output, format="JPEG", quality=85, optimize=True, progressive=True)
    return output.getvalue()
