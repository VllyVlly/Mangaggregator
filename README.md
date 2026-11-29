# Mangaggregator

Mangaggregator is a full-stack prototype for discovering manga, manhwa, and manhua across source websites. It combines web search, safe page fetching, metadata extraction, SQLite storage, and background reputation checks, with a React frontend for searching and browsing works.

## Current implementation

### Backend

- Flask API for stored-work search, work details and sources, lookup values, and queued discovery requests.
- SQLite schema and helpers for works, authors, genres, types, statuses, domains, sources, discovery jobs, reputation jobs, and URL/domain safety reports. Database initialization seeds the Manga, Manhwa, and Manhua types.
- Discovery searches the original title and type-specific variants, merges results, removes duplicate URLs, ranks candidates, fetches pages, extracts metadata, and stores accepted works and sources.
- The scraper validates URLs and destination IPs, pins the selected IP for fetching, disables redirects, verifies TLS, restricts protocols, and limits time and response size.
- VirusTotal reputation checks first use fresh cached reports and queue work when reports are missing or expired. A separate worker handles report lookups, URL submissions, analysis polling, persistence, retries, and stale-job recovery.

### Frontend

- React, Vite, and Tailwind interface with project information, work search, work details, source links, and a discovery queue.
- The Vite development server proxies `/api` requests to the Flask API on port 5000.

### LLM extraction

- Gemini is wired into the discovery pipeline as a fallback when the regular extractor lacks required metadata.
- An `extract_metadata_qwen()` helper can call a local Ollama server running `qwen3.5:2b`, but local Qwen support is **not fully implemented**: the discovery pipeline still calls Gemini, and Qwen has not yet been integrated as a selectable provider or verified end to end.

## Known limitations

- Search relevance and metadata extraction still vary across websites. Search providers may rate-limit requests, and source websites may block or redirect the scraper.
- Reputation results are scheduled and stored, but the current frontend/API does not provide a complete reputation display or safety policy for users.
- The discovery and reputation workers are separate processes. Starting the Flask API alone does not start either worker.
- The SQLite filename is relative to the process working directory. Run backend commands from the repository root so the API and both workers use the same `manga_finder.db` file.
- The backend dependencies are not pinned in a `requirements.txt` or project manifest.
- Existing automated tests cover URL validation and HTTP-fetch behavior; the full discovery, database, worker, and frontend flows are not covered end to end.

## Setup

### Backend

Use Python and create a virtual environment from the repository root:

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install Flask requests pycurl ddgs beautifulsoup4 python-dotenv google-genai pytest
```

On Windows PowerShell, activate the environment with:

```powershell
.venv\Scripts\Activate.ps1
```

PycURL may require platform-specific system libraries or a compatible wheel.

Create a root `.env` file for the external services used by the workers and metadata extraction:

```dotenv
GEMINI_API_KEY=your_gemini_api_key
VIRUSTOTAL_API_KEY=your_virustotal_api_key
```

Keep real API keys in `.env`; do not commit them. The Flask API initializes the database when imported. Its path is relative, so start all backend commands from the repository root.

### Frontend

In another terminal:

```bash
cd frontend
npm ci
npm run dev -- --host 0.0.0.0
```

Open the Vite URL printed in the terminal, usually `http://localhost:5173`.

## Run the application locally

Run each process in its own terminal, from the repository root unless noted otherwise:

1. Flask API:

   ```bash
   python -m flask --app backend.app run
   ```

2. Discovery worker:

   ```bash
   python -m backend.discovery_worker
   ```

3. VirusTotal reputation worker (requires `VIRUSTOTAL_API_KEY`):

   ```bash
   python -m backend.worker
   ```

4. Frontend: follow the frontend steps above.

The frontend first searches works already in SQLite. If none match, it submits a discovery job; the discovery worker must be running to process it. Validated candidates schedule reputation jobs; the reputation worker must be running to process those. Ollama is optional and is not yet selected by the discovery pipeline.

## API routes

| Method and route | Purpose |
| --- | --- |
| `GET /api/works` | Search and paginate stored works. Optional filters: `title`, `genre`, `type`, `status`, `page_num`, and `limit`. |
| `GET /api/works/<work_id>` | Get work details and sources. |
| `GET /api/works/<work_id>/sources` | Get sources for a work. |
| `GET /api/genres` | Get stored genres. |
| `GET /api/types` | Get stored work types. |
| `GET /api/statuses` | Get stored statuses. |
| `POST /api/discovery-jobs` | Queue a discovery request with a JSON body such as `{"title":"One Piece"}`. |
| `GET /api/discovery-jobs/<job_id>` | Get discovery-job status and results. |

## Tests

Run the existing backend tests from the repository root:

```bash
python -m pytest
```

These tests do not replace end-to-end verification of the discovery and worker pipeline. The frontend package currently has no test script.
