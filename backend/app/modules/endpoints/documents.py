"""Turns an uploaded file into pages: text already inside a PDF, or base64 PNGs for a vision model."""

import asyncio
import base64
import io
import threading
import unicodedata
from dataclasses import dataclass

import pypdfium2 as pdfium
import pypdfium2.raw as pdfium_c
from PIL import Image, ImageOps, UnidentifiedImageError

from app.core.errors import AppError

MAX_PIXELS = 80_000_000
ALLOWED_FORMATS = ["PNG", "JPEG", "WEBP", "TIFF", "BMP"]
_pdf_lock = threading.Lock()  # PDFium is not thread-safe.


MIN_TEXT = 20  # Characters. Less is often only a page number beside something drawn.
MAX_PICTURE_SHARE = 0.3  # Of the page. More may be a scan, whose hidden text is often wrong.
MAX_ODD_SHARE = 0.02  # Of the characters. Broken fonts give symbols that mean nothing.


@dataclass
class Page:
    """Has text, or an image for the model to read. Never both."""

    text: str | None = None
    image: str | None = None


async def load_pages(data: bytes, max_pages: int, max_side: int, use_text: bool = False) -> list[Page]:
    """With use_text, PDF pages that hold usable text are not turned into images."""
    if not data:
        raise AppError(422, "empty_file", "The file is empty.")
    if data[:1024].lstrip().startswith(b"%PDF-"):
        return await asyncio.to_thread(_read_pdf, data, max_pages, max_side, use_text)
    return [Page(image=i) for i in await asyncio.to_thread(_read_image, data, max_pages, max_side)]


def _too_many(max_pages: int) -> AppError:
    return AppError(413, "too_many_pages", f"The file has more than {max_pages} pages.")


def _text_of(page: pdfium.PdfPage) -> str | None:
    """The page's own text, or None when the model should look at the page instead."""
    for index in range(pdfium_c.FPDFPage_GetAnnotCount(page)):
        note = pdfium_c.FPDFPage_GetAnnot(page, index)
        kind = pdfium_c.FPDFAnnot_GetSubtype(note)
        pdfium_c.FPDFPage_CloseAnnot(note)
        if kind not in (pdfium_c.FPDF_ANNOT_LINK, pdfium_c.FPDF_ANNOT_POPUP):
            return None  # Filled form fields and stamps are not part of the page's text.
    width, height = page.get_size()
    pictures = 0.0
    for item in page.get_objects(filter=[pdfium_c.FPDF_PAGEOBJ_IMAGE]):
        left, bottom, right, top = item.get_bounds()
        pictures += abs(right - left) * abs(top - bottom)
    if pictures > width * height * MAX_PICTURE_SHARE:
        return None
    text = page.get_textpage().get_text_range().replace("\r\n", "\n").strip()
    # PDFium marks a hyphen at the end of a line with one of these.
    text = text.replace("\ufffe", "-").replace("\x02", "-")
    odd = sum(c == "\ufffd" or (c not in "\n\t" and unicodedata.category(c) in ("Cc", "Co", "Cn")) for c in text)
    return text if len(text) >= MIN_TEXT and odd <= len(text) * MAX_ODD_SHARE else None


def _read_pdf(data: bytes, max_pages: int, max_side: int, use_text: bool) -> list[Page]:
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
                text = _text_of(page) if use_text else None
                if text is not None:
                    pages.append(Page(text=text))
                    continue
                scale = min(3.0, max_side / max(*page.get_size(), 1))
                pages.append(Page(image=_encode(page.render(scale=scale).to_pil(), max_side)))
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
