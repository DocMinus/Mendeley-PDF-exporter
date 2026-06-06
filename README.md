# Mendeley PDF Exporter

A lightweight script that bulk-downloads all PDFs from your Mendeley library via the official API.

Mendeley doesn't support full library download with attached files anymore, and if you have a large
library and want your PDFs on your local computer, this script will remedy that.

## Setup

1. Register an app at [dev.mendeley.com](https://dev.mendeley.com) and set the
   redirect URL to match `http://localhost:{PORT}/callback`. Make sure the port number
   doesn't clash with existing ones.

2. Copy `config.py.example` to `config.py` and fill in your credentials and port:
   ```python
   CLIENT_ID = "your_client_id"
   CLIENT_SECRET = "your_client_secret"
   PORT = 5041  # must match your Mendeley app's redirect URL
   ```

3. Install dependencies (only `requests` and `flask` are needed — UV is used here but any package manager works):
   ```bash
   uv sync
   ```

## Usage

```bash
uv run mendeley_download.py
```

A browser window will open for Mendeley login. After authorizing, the script fetches your library and
downloads all PDFs into `./mendeley_pdfs/`. Already-downloaded files are skipped, so re-running is safe.

## Optional - Inspecting downloaded PDFs

`inspect_pdfs.py` scans `./mendeley_pdfs/` and classifies each PDF by content type, writing results to `pdf_inspection.json`.
This might come in handy if you intend to furhter pdfs elsewhere.

Each PDF is labelled as one of:
- `text` — selectable text content (≥80% of pages)
- `image` — scanned/image-only pages (≥80% of pages), not OCR'd
- `mixed` — combination of text and image pages
- `mendeley_wrapped` — PDF wrapped by Mendeley Desktop (detected via metadata or cover page)
- `error` — could not be opened or is empty

```bash
uv run inspect_pdfs.py
```

Requires `pymupdf` (`fitz`). Add it to your environment with `uv add pymupdf`.

## Terms

Each user must register their own Mendeley developer app and accept Mendeley's developer terms at
[dev.mendeley.com](https://dev.mendeley.com). Use of this tool is subject to the
[Mendeley Terms of Use](https://www.mendeley.com/terms/).

## License
MIT
