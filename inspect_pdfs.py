import json
import sys
from pathlib import Path

import fitz  # pymupdf


PDF_DIR = Path("mendeley_pdfs")
OUTPUT = Path("pdf_inspection.json")

# Fraction of pages that must be image-only to call the whole PDF "image"
IMAGE_THRESHOLD = 0.8


def classify_page(page: fitz.Page) -> str:
    """Return 'text', 'image', or 'mixed' for a single page."""
    blocks = page.get_text("dict", flags=fitz.TEXT_PRESERVE_WHITESPACE)["blocks"]
    has_text = any(b["type"] == 0 and b.get("lines") for b in blocks)
    has_image = any(b["type"] == 1 for b in blocks)

    if has_text and has_image:
        return "mixed"
    if has_text:
        return "text"
    if has_image:
        return "image"
    # Blank page — treat as image (no selectable content)
    return "image"


def is_mendeley_wrapped(doc: fitz.Document) -> bool:
    """Return True if PDF appears to be wrapped by Mendeley Desktop."""
    meta = doc.metadata or {}
    producer = (meta.get("producer") or "").lower()
    creator = (meta.get("creator") or "").lower()
    if "mendeley" in producer or "mendeley" in creator:
        return True
    # Check first-page text for Mendeley cover markers
    if doc.page_count > 0:
        first_text = doc[0].get_text().lower()
        if "mendeley" in first_text and ("downloaded" in first_text or "library" in first_text):
            return True
    return False


def inspect_pdf(path: Path) -> dict:
    try:
        doc = fitz.open(path)
    except Exception as exc:
        return {"type": "error", "error": str(exc)}

    page_count = doc.page_count
    if page_count == 0:
        doc.close()
        return {"type": "error", "pages": 0, "error": "empty PDF"}

    meta = doc.metadata or {}
    mendeley_wrap = is_mendeley_wrapped(doc)

    page_types = [classify_page(doc[i]) for i in range(page_count)]
    image_pages = page_types.count("image")
    text_pages = page_types.count("text")
    mixed_pages = page_types.count("mixed")
    doc.close()

    image_ratio = image_pages / page_count
    text_ratio = (text_pages + mixed_pages) / page_count

    if mendeley_wrap:
        pdf_type = "mendeley_wrapped"
    elif image_ratio >= IMAGE_THRESHOLD:
        pdf_type = "image"
    elif text_ratio >= IMAGE_THRESHOLD:
        pdf_type = "text"
    else:
        pdf_type = "mixed"

    return {
        "type": pdf_type,
        "pages": page_count,
        "text_pages": text_pages,
        "image_pages": image_pages,
        "mixed_pages": mixed_pages,
        "producer": meta.get("producer") or "",
        "creator": meta.get("creator") or "",
    }


def main():
    pdfs = sorted(PDF_DIR.glob("*.pdf"))
    if not pdfs:
        print(f"No PDFs found in {PDF_DIR}/", file=sys.stderr)
        sys.exit(1)

    print(f"Inspecting {len(pdfs)} PDFs...", flush=True)
    results = {}
    for i, path in enumerate(pdfs, 1):
        results[path.name] = inspect_pdf(path)
        if i % 50 == 0 or i == len(pdfs):
            print(f"  {i}/{len(pdfs)}", flush=True)

    OUTPUT.write_text(json.dumps(results, indent=2))
    print(f"\nWrote {OUTPUT}")

    # Summary
    from collections import Counter
    counts = Counter(v["type"] for v in results.values())
    print("\nSummary:")
    for k, n in sorted(counts.items()):
        print(f"  {k:20s} {n}")


if __name__ == "__main__":
    main()
