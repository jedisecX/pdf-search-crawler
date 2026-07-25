# PDF Search Crawler (Termux)

Termux-compatible PDF crawler that:

- Searches DuckDuckGo with `filetype:pdf` queries
- Uses rotating realistic User-Agents
- Downloads PDFs in parallel (thread pool)
- Deduplicates by SHA-256 content hash
- Remembers previously seen hashes across runs

## Requirements (Termux)

```bash
pkg install python -y
pip install requests duckduckgo-search
```

## Usage

1. Edit the `SEARCH_QUERIES` list inside `pdf_crawler.py`
2. Run:

```bash
python pdf_crawler.py
```

PDFs are saved to `~/downloaded_pdfs/`
Hash database is stored in `~/downloaded_pdfs/known_hashes.json`

## Features

- Parallel downloads (`MAX_WORKERS = 4`)
- Content-based deduplication (SHA-256)
- Resume-friendly (skips already-seen content)
- Mobile-friendly User-Agents
- Safe for Termux

## Config

Key settings at the top of the script:

- `SEARCH_QUERIES`
- `MAX_PDFS`
- `MAX_WORKERS`
- `OUTPUT_DIR`
