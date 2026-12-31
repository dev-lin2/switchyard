"""Turns an uploaded image or PDF into the base64 PNG pages a vision model expects."""

import asyncio
import base64
import io
import threading

import pypdfium2 as pdfium
from PIL import Image, ImageOps, UnidentifiedImageError

from app.core.errors import AppError

MAX_PIXELS = 80_000_000
ALLOWED_FORMATS = ["PNG", "JPEG", "WEBP", "TIFF", "BMP"]
_pdf_lock = threading.Lock()  # PDFium is not thread-safe.


async def load_pages(data: bytes, max_pages: int, max_side: int) -> list[str]:
    if not data:
        raise AppError(422, "empty_file", "The file is empty.")
    reader = _read_pdf if data[:1024].lstrip().startswith(b"%PDF-") else _read_image
    return await asyncio.to_thread(reader, data, max_pages, max_side)


def _too_many(max_pages: int) -> AppError:
    return AppError(413, "too_many_pages", f"The file has more than {max_pages} pages.")


def _read_pdf(data: bytes, max_pages: int, max_side: int) -> list[str]:
    with _pdf_lock:
        try:
            pdf = pdfium.PdfDocument(data)
        except pdfium.PdfiumError as exc:
            raise AppError(422, "unreadable_file", "The PDF is damaged or password-protected.") from exc
        try:
            if len(pdf) > max_pages:
                raise _too_many(max_pages)
            pages = []
            for page in pdf:
                scale = min(3.0, max_side / max(*page.get_size(), 1))
                pages.append(_encode(page.render(scale=scale).to_pil(), max_side))
            return pages
        except pdfium.PdfiumError as exc:
            raise AppError(422, "unreadable_file", "A page in the PDF could not be read.") from exc
        finally:
            pdf.close()


def _read_image(data: bytes, max_pages: int, max_side: int) -> list[str]:
    try:
        with Image.open(io.BytesIO(data), formats=ALLOWED_FORMATS) as image:
            frames = getattr(image, "n_frames", 1)  # Multi-page TIFF
            if frames > max_pages:
                raise _too_many(max_pages)
            pages = []
            for index in range(frames):
                image.seek(index)
                if image.width * image.height > MAX_PIXELS:
                    raise AppError(413, "image_too_large", "The image has too many pixels.")
                pages.append(_encode(ImageOps.exif_transpose(image), max_side))
            return pages
    except (UnidentifiedImageError, OSError, ValueError, SyntaxError, Image.DecompressionBombError) as exc:
        raise AppError(415, "unsupported_file", "Send a PDF, PNG, JPEG, WebP, TIFF or BMP file.") from exc


def _encode(image: Image.Image, max_side: int) -> str:
    if image.mode in ("RGBA", "LA", "P"):  # Put transparent images on white, not black.
        rgba = image.convert("RGBA")
        image = Image.new("RGB", rgba.size, "white")
        image.paste(rgba, mask=rgba.getchannel("A"))
    image = image.convert("RGB")
    image.thumbnail((max_side, max_side))
    out = io.BytesIO()
    image.save(out, "PNG")
    return base64.b64encode(out.getvalue()).decode()
