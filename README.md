# Mangaggregator

Mangaggregator is an early-stage manga and webtoon discovery project. The repository contains a Flask read API, a SQLite data layer, scraping and metadata-extraction components, URL destination checks, and initial VirusTotal reputation helpers. The discovery flow is not complete, and there is no implemented frontend yet.

## Current state

Implemented code includes:

- SQLite schema and CRUD/query helpers for works, genres, types, statuses, source URLs, domains, and domain safety reports.
- A Flask API for searching stored works and retrieving works and filter options.
- Web-search result scoring and ranking, HTML fetch/parsing, JSON-LD and metadata extraction, and optional Gemini-assisted metadata extraction.
- URL validation and normalization helpers, DNS resolution, public-IP checks, and a `pycurl` fetcher that pins the chosen IP, disables redirects and proxy use, verifies TLS, restricts protocols, limits response size, and accepts HTML content types.
- VirusTotal v3 helpers for domain and URL report lookup, URL submission, and analysis retrieval.

Work in progress and limitations:

- `discover_work()` searches, ranks, fetches, and validates candidates, but it does not yet aggregate or persist the results; the function currently has no completed return flow.
- VirusTotal helpers are not orchestrated with discovery. The database has a `domain_safety_reports` table and an insert helper, but no report lookup/cache workflow, reputation-job queue, worker, or retry scheduling is implemented.
- The Flask API only reads existing database records. It has no route to trigger discovery or submit data.
- The `frontend/` directory currently contains no application files.
- There is no tracked dependency manifest (`requirements.txt`, `pyproject.toml`, or equivalent). `tests/tests_http.py` imports `backend.scraper`, while the current module is named `backend/scrapper.py`; verify/update this mismatch before relying on the HTTP tests.

## Stack

- Python, Flask, and SQLite
- `requests` and `pycurl` for HTTP work
- `ddgs` for web search
- Beautiful Soup for HTML parsing
- Google Gen AI SDK for optional Gemini metadata extraction
- VirusTotal API v3 for reputation lookups

SQLite is part of Python's standard library. No frontend framework is present in the current checkout.

## Setup

Use Python 3.10 or newer. From the repository root, create and activate a virtual environment, then install the dependencies imported by the current code:

```bash
python -m venv .venv
```

Windows PowerShell:

```powershell
.venv\Scripts\Activate.ps1
```

macOS/Linux:

```bash
source .venv/bin/activate
```

Install the backend and test dependencies:

```bash
python -m pip install Flask requests pycurl ddgs beautifulsoup4 python-dotenv google-genai pytest
```

`pycurl` may require platform-specific system libraries or a compatible wheel. These dependencies are inferred from imports because the repository does not currently declare or pin them.

Create a `.env` file in the repository root as needed:

```dotenv
GEMINI_API_KEY=your_gemini_api_key
VIRUSTOTAL_API_KEY=your_virustotal_api_key
```

`GEMINI_API_KEY` is read when `backend.scrapper` is imported; the Gemini client is initialized at module import. It is used for the fallback metadata extraction path. `VIRUSTOTAL_API_KEY` is required by `init_virustotal()` in `backend.reputation`. The Flask API itself does not import either module and does not require these keys to serve database reads. Keep real credentials out of version control; `.env` is ignored by Git.

## Initialize and run the Flask backend

From the repository root, initialize the SQLite schema once:

```bash
python -c "from backend.database import init_database; init_database()"
```

This creates `manga_finder.db` in the current working directory. The database path is currently a relative constant in `backend/database.py`, so run commands from the repository root to use the expected file.

Start the Flask development server:

```bash
python -m flask --app backend.app run
```

The API reads existing rows; the repository does not include a seed-data command or data import flow. An empty newly initialized database therefore returns empty result lists until records are added through the database helpers or another data-loading process.

## API endpoints

These GET routes are defined in `backend/app.py`:

| Endpoint | Behavior |
| --- | --- |
| `/api/works` | Search and paginate stored works. Optional query parameters: `title`, `genre`, `type`, `status`, `page_num` (default `1`), and `limit` (default `20`, maximum `100`). Returns `results`, `total`, `page`, `limit`, and `total_pages`. |
| `/api/works/<work_id>` | Return one work with its genres and sources, or `404` if not found. |
| `/api/genres` | Return the stored genre names. |
| `/api/types` | Return the stored work types. |
| `/api/statuses` | Return the stored work statuses. |

Invalid pagination values return `400`. The API does not currently expose security reports or invoke scraping/reputation checks.

## Security and reputation status

The fetch path includes URL scheme/credential/port validation, DNS resolution, rejection of non-public destination IPs, and IP pinning during the HTTP request to reduce DNS-rebinding risk. It also disables redirects and proxies, enables TLS verification, restricts protocols to HTTP/HTTPS, imposes timeouts and a response-size cap, and only accepts HTML/XHTML content. These protections are implemented in the scraping path; they do not mean the full discovery pipeline or a production security review is complete.

`backend/reputation.py` contains VirusTotal request helpers and handles common HTTP conditions such as missing reports, authentication/permission failures, and rate limits. It does not yet provide an end-to-end reputation decision, persistence integration, asynchronous processing, or retries. No report should be treated as safe merely because a lookup is missing or unavailable; the full policy and workflow remain to be implemented.

## Planned features and pipeline

Planned work:

- Finish discovery and save deduplicated manga, metadata, genres, and source URLs.
- Add cached VirusTotal reports, persistent reputation jobs, background processing, and retries.
- Define how safe, malicious, suspicious, and unavailable checks affect source inclusion.
- Expose discovery through the API and build a frontend.

The graph below is the intended end-to-end flow; several steps are not implemented yet.

```mermaid
flowchart TD
    A[Search title] --> B[Search web and rank candidates]
    B --> C[Validate URL and public destination]
    C --> D[Fetch HTML with request limits]
    D --> E[Extract and validate metadata]
    E --> F[Check cached domain and URL reports]
    F -->|Cache hit| I[Apply source policy]
    F -->|Missing report| G[Queue reputation job]
    G --> H[Worker checks VirusTotal and polls analysis]
    H --> J[Save report and job status]
    J --> I
    I -->|Allowed by policy| K[Persist work and source]
    I -->|Blocked or unresolved| L[Skip or hold source]
    K --> M[Return through API to frontend]
```

Suggested implementation order: complete discovery and persistence; add report/job database operations; implement the queue, VirusTotal orchestration, and retry flow; connect API and frontend; then test the integrated pipeline.
