#!/usr/bin/env python3
"""
Search-engine PDF Crawler
+ Hash Deduplication
+ Parallel Downloads
Termux compatible
"""

import os
import time
import random
import hashlib
import json
import threading
import requests
from urllib.parse import urlparse
from concurrent.futures import ThreadPoolExecutor, as_completed
from duckduckgo_search import DDGS

# ==================== CONFIG ====================
SEARCH_QUERIES = [
    "filetype:pdf cybersecurity report",
    "filetype:pdf site:cisa.gov",
    "filetype:pdf site:nist.gov",
]

MAX_RESULTS_PER_QUERY = 25
MAX_PDFS = 50
DELAY = (1.0, 2.2)              # smaller delay because we have parallel workers
TIMEOUT = 25
MAX_WORKERS = 4                 # parallel download threads (3–5 is safe on Termux)

OUTPUT_DIR = os.path.expanduser("~/downloaded_pdfs")
HASH_DB_FILE = os.path.join(OUTPUT_DIR, "known_hashes.json")

# =================================================

os.makedirs(OUTPUT_DIR, exist_ok=True)

USER_AGENTS = [
    "Mozilla/5.0 (Linux; Android 14; SM-S918B) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0.0.0 Mobile Safari/537.36",
    "Mozilla/5.0 (Linux; Android 13; Pixel 7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/125.0.0.0 Mobile Safari/537.36",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.5 Safari/605.1.15",
]

session = requests.Session()
lock = threading.Lock()          # protects shared data
downloaded_urls = set()
pdf_count = 0

# Load previously seen hashes
if os.path.exists(HASH_DB_FILE):
    with open(HASH_DB_FILE, "r") as f:
        known_hashes = set(json.load(f))
else:
    known_hashes = set()

print(f"Loaded {len(known_hashes)} known PDF hashes")


def save_hashes():
    with open(HASH_DB_FILE, "w") as f:
        json.dump(list(known_hashes), f)


def get_headers():
    return {
        "User-Agent": random.choice(USER_AGENTS),
        "Accept": "application/pdf,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
        "Accept-Language": "en-US,en;q=0.9",
        "Connection": "keep-alive",
    }


def safe_filename(url: str) -> str:
    name = os.path.basename(urlparse(url).path)
    if not name.lower().endswith(".pdf"):
        name = hashlib.md5(url.encode()).hexdigest()[:12] + ".pdf"
    name = "".join(c for c in name if c.isalnum() or c in "._- ")
    return name[:120]


def calculate_sha256(filepath: str) -> str:
    sha256 = hashlib.sha256()
    with open(filepath, "rb") as f:
        for chunk in iter(lambda: f.read(8192), b""):
            sha256.update(chunk)
    return sha256.hexdigest()


def download_pdf(url: str):
    global pdf_count

    with lock:
        if url in downloaded_urls or pdf_count >= MAX_PDFS:
            return
        downloaded_urls.add(url)

    try:
        headers = get_headers()
        r = session.get(url, headers=headers, timeout=TIMEOUT, stream=True, allow_redirects=True)
        r.raise_for_status()

        content_type = r.headers.get("Content-Type", "").lower()
        if "pdf" not in content_type and not url.lower().endswith(".pdf"):
            print(f"[SKIP] Not a PDF → {url}")
            return

        # Temporary file
        temp_name = f"temp_{int(time.time())}_{random.randint(1000,9999)}.pdf"
        temp_path = os.path.join(OUTPUT_DIR, temp_name)

        with open(temp_path, "wb") as f:
            for chunk in r.iter_content(chunk_size=8192):
                if chunk:
                    f.write(chunk)

        file_hash = calculate_sha256(temp_path)

        with lock:
            if file_hash in known_hashes:
                os.remove(temp_path)
                print(f"[DUP] Same content already exists → skipped")
                return

            # New unique PDF
            filename = safe_filename(url)
            final_path = os.path.join(OUTPUT_DIR, filename)

            if os.path.exists(final_path):
                base, ext = os.path.splitext(filename)
                final_path = os.path.join(OUTPUT_DIR, f"{base}_{file_hash[:8]}{ext}")

            os.rename(temp_path, final_path)

            known_hashes.add(file_hash)
            pdf_count += 1
            save_hashes()

            size = os.path.getsize(final_path) / 1024
            print(f"[PDF {pdf_count}] {os.path.basename(final_path)} ({size:.1f} KB) | {file_hash[:10]}...")

    except Exception as e:
        print(f"[ERROR] {url} → {e}")
        if 'temp_path' in locals() and os.path.exists(temp_path):
            try:
                os.remove(temp_path)
            except:
                pass


def search_pdfs(query: str, max_results: int = 25):
    print(f"\n[SEARCH] {query}")
    results = []
    try:
        with DDGS() as ddgs:
            for r in ddgs.text(query, max_results=max_results):
                link = r.get("href") or r.get("link")
                if link and (link.lower().endswith(".pdf") or "pdf" in link.lower()):
                    results.append(link)
    except Exception as e:
        print(f"[SEARCH ERROR] {e}")
    return results


def main():
    print("PDF Crawler | Hash Dedup + Parallel Downloads")
    print(f"Workers: {MAX_WORKERS} | Saving to: {OUTPUT_DIR}\n")

    all_pdf_urls = set()

    # --- Sequential search phase ---
    for query in SEARCH_QUERIES:
        found = search_pdfs(query, MAX_RESULTS_PER_QUERY)
        print(f"   → found {len(found)} PDF links")
        all_pdf_urls.update(found)
        time.sleep(random.uniform(2.0, 3.5))

    all_pdf_urls = list(all_pdf_urls)
    print(f"\nTotal unique PDF links collected: {len(all_pdf_urls)}")
    print(f"Starting parallel downloads with {MAX_WORKERS} threads...\n")

    # --- Parallel download phase ---
    with ThreadPoolExecutor(max_workers=MAX_WORKERS) as executor:
        futures = [executor.submit(download_pdf, url) for url in all_pdf_urls]

        for future in as_completed(futures):
            # just to catch any unexpected errors
            try:
                future.result()
            except Exception as e:
                print(f"[THREAD ERROR] {e}")

    print(f"\nFinished.")
    print(f"New PDFs downloaded this run: {pdf_count}")
    print(f"Total unique hashes known:   {len(known_hashes)}")
    print(f"Folder: {OUTPUT_DIR}")


if __name__ == "__main__":
    main()
