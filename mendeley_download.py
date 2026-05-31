import os
import re
import threading
import time
import webbrowser

import requests
from flask import Flask
from flask import request as flask_request

from config import CLIENT_ID, CLIENT_SECRET, DOWNLOAD_DIR, PORT, REDIRECT_URI

# --- OAuth2 ---

AUTH_URL = "https://api.mendeley.com/oauth/authorize"
TOKEN_URL = "https://api.mendeley.com/oauth/token"
SCOPE = "all"

app = Flask(__name__)
auth_code = None


@app.route("/callback")
def callback():
    global auth_code
    auth_code = flask_request.args.get("code")
    print(f"\n[callback received] code={'yes' if auth_code else 'MISSING'}")
    return "<h2>Auth complete. You can close this tab and return to the terminal.</h2>"


def get_auth_code():
    params = {
        "client_id": CLIENT_ID,
        "redirect_uri": REDIRECT_URI,
        "response_type": "code",
        "scope": SCOPE,
    }
    url = requests.Request("GET", AUTH_URL, params=params).prepare().url
    print(f"\nOpening browser for Mendeley login...\n{url}\n")
    webbrowser.open(url)

    # host='0.0.0.0' catches both 127.0.0.1 and ::1 (macOS may route localhost to IPv6)
    thread = threading.Thread(target=lambda: app.run(host="0.0.0.0", port=PORT, debug=False))
    thread.daemon = True
    thread.start()

    print("Waiting for OAuth callback...")
    while auth_code is None:
        time.sleep(0.5)
    return auth_code


def get_access_token(code):
    resp = requests.post(
        TOKEN_URL,
        data={
            "grant_type": "authorization_code",
            "code": code,
            "redirect_uri": REDIRECT_URI,
        },
        auth=(CLIENT_ID, CLIENT_SECRET),
    )
    resp.raise_for_status()
    return resp.json()["access_token"]


# --- Helpers ---


def safe_filename(title, doc_id, index=None):
    name = re.sub(r'[\\/*?:"<>|]', "", title or "untitled")
    name = re.sub(r"\s+", "_", name.strip())
    name = name[:80]
    suffix = f"_{index}" if index is not None else ""
    return f"{name}_{doc_id[:8]}{suffix}.pdf"


def get_all_documents(token):
    headers = {"Authorization": f"Bearer {token}"}
    docs = []
    url = "https://api.mendeley.com/documents"
    params = {"limit": 500, "view": "all"}

    while url:
        resp = requests.get(url, headers=headers, params=params)
        resp.raise_for_status()
        docs.extend(resp.json())
        print(f"  Fetched {len(docs)} documents so far...")

        link_header = resp.headers.get("Link", "")
        next_url = None
        for part in link_header.split(","):
            part = part.strip()
            if 'rel="next"' in part:
                next_url = part.split(";")[0].strip().strip("<>")
        url = next_url
        params = {}

    return docs


def get_file_ids(token, doc_id):
    """Return all file IDs attached to a document."""
    headers = {"Authorization": f"Bearer {token}"}
    resp = requests.get(
        "https://api.mendeley.com/files",
        headers=headers,
        params={"document_id": doc_id},
    )
    if resp.status_code != 200:
        return []
    return [f["id"] for f in resp.json()]


def download_file(token, file_id, filepath):
    headers = {
        "Authorization": f"Bearer {token}",
        "Accept": "application/pdf",
    }
    resp = requests.get(
        f"https://api.mendeley.com/files/{file_id}",
        headers=headers,
        stream=True,
    )
    if resp.status_code == 200:
        with open(filepath, "wb") as f:
            for chunk in resp.iter_content(chunk_size=8192):
                f.write(chunk)
        return True
    else:
        print(f"    Could not download file {file_id}: HTTP {resp.status_code}")
        return False


# --- Main ---


def main():
    os.makedirs(DOWNLOAD_DIR, exist_ok=True)

    print("=== Mendeley PDF Bulk Downloader ===\n")

    code = get_auth_code()
    token = get_access_token(code)
    print("Authenticated successfully.\n")

    print("Fetching library...")
    docs = get_all_documents(token)
    print(f"\nTotal documents: {len(docs)}")

    with_files = [d for d in docs if d.get("file_attached")]
    print(f"Documents with files attached: {len(with_files)}")
    if docs and not with_files:
        sample = docs[0]
        print(f"  [debug] Sample document keys: {list(sample.keys())}")
        print(f"  [debug] file_attached value on first doc: {sample.get('file_attached')!r}")
    print()

    success = 0
    fail = 0

    for i, doc in enumerate(with_files, 1):
        title = doc.get("title", "untitled")
        doc_id = doc["id"]

        file_ids = get_file_ids(token, doc_id)
        if not file_ids:
            print(f"[{i}/{len(with_files)}] No files found: {title[:80]}")
            fail += 1
            continue

        for idx, file_id in enumerate(file_ids):
            index = idx if len(file_ids) > 1 else None
            filename = safe_filename(title, doc_id, index=index)
            filepath = os.path.join(DOWNLOAD_DIR, filename)

            if os.path.exists(filepath):
                print(f"[{i}/{len(with_files)}] Skipping (already exists): {filename}")
                success += 1
                continue

            label = f"{title[:70]} (file {idx + 1}/{len(file_ids)})" if len(file_ids) > 1 else title[:80]
            print(f"[{i}/{len(with_files)}] Downloading: {label}")
            ok = download_file(token, file_id, filepath)
            if ok:
                success += 1
            else:
                fail += 1

            time.sleep(0.3)

    print(f"\n=== Done ===")
    print(f"Downloaded: {success}  |  Failed: {fail}")
    print(f"Files saved to: {os.path.abspath(DOWNLOAD_DIR)}")


if __name__ == "__main__":
    main()
