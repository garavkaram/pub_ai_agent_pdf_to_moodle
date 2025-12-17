#!/usr/bin/env python3
# Om Shree Ganeshay Namah

"""
Phase 1: PDF -> cleaned text -> chunking
Usage:
    python phase1_extract_chunk.py --input path/to/file.pdf --out outputs/sample_chunks.json
"""

import argparse
import json
import os
import re
import sys
from typing import List

try:
    import fitz  # PyMuPDF
except Exception as e:
    print("Missing dependency 'PyMuPDF'. Install with: pip install pymupdf")
    raise

# Optional OCR fallback
OCR_AVAILABLE = False
try:
    from pdf2image import convert_from_path
    import pytesseract
    OCR_AVAILABLE = True
except Exception:
    OCR_AVAILABLE = False


def pdf_to_text(p: str) -> str:
    """
    Extracts text from PDF using PyMuPDF.
    If extraction yields very little text and OCR is available, uses OCR.
    """
    doc = fitz.open(p)
    pages_text = []
    for page in doc:
        txt = page.get_text("text")
        pages_text.append(txt if txt is not None else "")

    full_text = "\n".join(pages_text).strip()
    # If almost empty and OCR is available, fallback
    if (len(full_text) < 200) and OCR_AVAILABLE:
        print("Low text extracted; attempting OCR fallback (this requires poppler & tesseract).")
        ocr_text = ocr_pdf_to_text(p)
        return ocr_text
    return clean_text(full_text)


def ocr_pdf_to_text(pdf_path: str) -> str:
    """
    OCR fallback using pdf2image + pytesseract.
    Requires: poppler (system) and tesseract-ocr installed.
    """
    pages = convert_from_path(pdf_path, dpi=200)
    ocr_pages = []
    for i, img in enumerate(pages):
        txt = pytesseract.image_to_string(img)
        ocr_pages.append(txt)
    return clean_text("\n".join(ocr_pages))


def clean_text(text: str) -> str:
    """
    Basic cleaning:
      - Normalize line endings
      - Remove repeated whitespace
      - Remove stray headers/footers heuristically (simple)
    """
    if not text:
        return ""

    # normalize CRLF and stray carriage returns
    text = text.replace('\r\n', '\n').replace('\r', '\n')

    # remove multiple successive whitespace lines
    text = re.sub(r'\n{3,}', '\n\n', text)

    # strip leading/trailing spaces per line
    lines = [ln.strip() for ln in text.splitlines()]
    # drop lines that are just page numbers / small garbage
    clean_lines = []
    for ln in lines:
        # drop lines that are just a number or very short like "Page 5"
        if re.fullmatch(r'Page\s*\d+|^\d+$', ln, flags=re.IGNORECASE):
            continue
        clean_lines.append(ln)
    joined = "\n".join([ln for ln in clean_lines if ln != ""])
    # collapse excessive internal whitespace
    joined = re.sub(r'[ ]{2,}', ' ', joined)
    return joined.strip()


def chunk_text(text: str, max_length: int = 2000, overlap: int = 200) -> List[str]:
    """
    Chunk text preserving paragraph boundaries. Returns list of chunks (strings).
    - max_length: target max characters per chunk.
    - overlap: characters to overlap between consecutive chunks (helps LLM context).
    """
    if not text:
        return []

    # Normalize whitespace
    cleaned = re.sub(r'\s+', ' ', text).strip()

    chunks = []
    start = 0
    text_len = len(cleaned)

    while start < text_len:
        end = start + max_length

        # avoid splitting in the middle of a sentence if possible
        if end < text_len:
            # look backward for nearest sentence boundary
            boundary = max(
                cleaned.rfind('. ', start, end),
                cleaned.rfind('? ', start, end),
                cleaned.rfind('! ', start, end),
                cleaned.rfind('; ', start, end),
            )
            if boundary != -1 and boundary > start:
                end = boundary + 2  # include punctuation

        chunk = cleaned[start:end].strip()
        chunks.append(chunk)

        # apply overlap
        start = end - overlap

    return chunks

def save_chunks_json(chunks: List[str], out_path: str, meta: dict = None):
    data = {
        "meta": meta or {},
        "chunks": [{"id": i, "text": c} for i, c in enumerate(chunks) if c.strip()]
    }
    os.makedirs(os.path.dirname(out_path) or ".", exist_ok=True)
    with open(out_path, "w", encoding="utf8") as f:
        json.dump(data, f, indent=2, ensure_ascii=False)
    print(f"Saved {len(chunks)} chunks to {out_path}")


def preview_chunks(chunks: List[str], n: int = 3):
    for i, c in enumerate(chunks[:n]):
        print("=" * 60)
        print(f"CHUNK {i} (len={len(c)} chars)\n")
        print(c[:1000])
        print("\n")


def parse_args():
    p = argparse.ArgumentParser(description="PDF -> Clean text -> Chunking (Phase1)")
    p.add_argument("--input", "-i", required=True, help="Path to input PDF")
    p.add_argument("--out", "-o", default="outputs/chunks.json", help="Output JSON file")
    p.add_argument("--maxlen", type=int, default=2000, help="Max characters per chunk")
    p.add_argument("--overlap", type=int, default=200, help="Characters of overlap between chunks")
    p.add_argument("--preview", action="store_true", help="Print preview of first chunks")
    return p.parse_args()


def main():
    args = parse_args()
    pdf_path = args.input
    out_file = args.out
    if not os.path.exists(pdf_path):
        print("Input PDF not found:", pdf_path)
        sys.exit(1)

    print("Extracting text from:", pdf_path)
    text = pdf_to_text(pdf_path)
    if not text:
        print("Warning: extracted text is empty.")
    print("Total extracted chars:", len(text))

    print("Chunking (maxlen=%d overlap=%d)..." % (args.maxlen, args.overlap))
    chunks = chunk_text(text, max_length=args.maxlen, overlap=args.overlap)
    save_chunks_json(chunks, out_file, meta={"source": os.path.basename(pdf_path), "total_chars": len(text)})

    if args.preview:
        preview_chunks(chunks, n=3)


if __name__ == "__main__":
    main()
