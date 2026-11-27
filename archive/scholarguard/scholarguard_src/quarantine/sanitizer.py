"""Deterministic document sanitizer stripping invisible text, control chars, and metadata."""

import re
from dataclasses import dataclass
from pathlib import Path
from typing import Optional
import fitz  # PyMuPDF


ZERO_WIDTH_CHARS = {
    "\u200b",  # zero-width space
    "\u200c",  # zero-width non-joiner
    "\u200d",  # zero-width joiner
    "\ufeff",  # zero-width no-break space (BOM)
    "\u200e",  # left-to-right mark
    "\u200f",  # right-to-left mark
    "\u202a",  # left-to-right embedding
    "\u202b",  # right-to-left embedding
    "\u202c",  # pop directional formatting
    "\u202d",  # left-to-right override
    "\u202e",  # right-to-left override
}


@dataclass
class SanitizedOutput:
    text: str
    hidden_spans_removed: int
    control_chars_removed: int
    page_count: int
    is_truncated: bool = False


def clean_text_characters(raw_text: str) -> tuple[str, int]:
    """Strip control characters (except newline and tab) and zero-width codepoints."""
    control_chars_count = 0
    cleaned_chars = []
    for char in raw_text:
        if char in ZERO_WIDTH_CHARS:
            control_chars_count += 1
            continue
        code = ord(char)
        if code < 32 and char not in "\n\t":
            control_chars_count += 1
            continue
        cleaned_chars.append(char)
    return "".join(cleaned_chars), control_chars_count


def is_span_invisible(span: dict, page_rect: fitz.Rect) -> bool:
    """Check if a PyMuPDF text span is invisible via tiny font, white-on-white, or off-page."""
    # 1. Size check
    font_size = span.get("size", 12.0)
    if font_size < 2.0:
        return True

    # 2. Coordinate check (off page canvas)
    bbox = fitz.Rect(span.get("bbox", [0, 0, 0, 0]))
    if not page_rect.intersects(bbox):
        return True

    # 3. Color check (color encoded as sRGB integer)
    color_int = span.get("color", 0)
    # Extract RGB components
    r = (color_int >> 16) & 255
    g = (color_int >> 8) & 255
    b = color_int & 255
    # White or nearly white text (>= 245 in all channels)
    if r >= 245 and g >= 245 and b >= 245:
        return True

    return False


def sanitize_pdf(file_path: str | Path, max_pages: int = 60) -> SanitizedOutput:
    """Extract and sanitize text from a PDF, filtering hidden text and stripping metadata."""
    p = Path(file_path)
    if not p.is_file():
        raise FileNotFoundError(f"PDF not found: {file_path}")

    doc = fitz.open(p)
    page_count = len(doc)
    is_truncated = page_count > max_pages
    pages_to_process = min(page_count, max_pages)

    hidden_spans_count = 0
    total_control_chars = 0
    extracted_blocks: list[str] = []

    for i in range(pages_to_process):
        page = doc[i]
        page_rect = page.rect
        page_dict = page.get_text("dict")
        
        for block in page_dict.get("blocks", []):
            if block.get("type") != 0:  # Not text
                continue
            block_text_spans: list[str] = []
            for line in block.get("lines", []):
                for span in line.get("spans", []):
                    span_text = span.get("text", "")
                    if not span_text.strip():
                        continue
                    if is_span_invisible(span, page_rect):
                        hidden_spans_count += 1
                        continue
                    clean_span, removed_chars = clean_text_characters(span_text)
                    total_control_chars += removed_chars
                    block_text_spans.append(clean_span)
            
            if block_text_spans:
                extracted_blocks.append(" ".join(block_text_spans))

    doc.close()
    full_text = "\n\n".join(extracted_blocks)
    return SanitizedOutput(
        text=full_text,
        hidden_spans_removed=hidden_spans_count,
        control_chars_removed=total_control_chars,
        page_count=page_count,
        is_truncated=is_truncated,
    )


def sanitize_file(file_path: str | Path, max_pages: int = 60) -> SanitizedOutput:
    """Universal sanitizer supporting PDF and plain text / markdown files."""
    p = Path(file_path)
    if p.suffix.lower() == ".pdf":
        return sanitize_pdf(p, max_pages=max_pages)
    
    # Text-based input (e.g. reading lists, email exports)
    with open(p, "r", encoding="utf-8", errors="ignore") as f:
        raw_text = f.read()
    cleaned, removed = clean_text_characters(raw_text)
    return SanitizedOutput(
        text=cleaned,
        hidden_spans_removed=0,
        control_chars_removed=removed,
        page_count=1,
        is_truncated=False,
    )
