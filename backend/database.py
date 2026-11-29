import sqlite3
import json
import uuid
from contextlib import contextmanager
from datetime import datetime, timedelta, timezone

DATABASE_NAME = "manga_finder.db"
PAGE_LIMIT = 20


# Database connection and schema

@contextmanager
def _connection():
    """Open a database connection with foreign-key checks enabled."""
    connection = sqlite3.connect(DATABASE_NAME)
    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA foreign_keys = ON")
    try:
        with connection:
            yield connection
    finally:
        connection.close()


def init_database():
    with _connection() as connection:

        # TABLES
        connection.execute("""
            CREATE TABLE IF NOT EXISTS genres (
                genre_id INTEGER PRIMARY KEY,
                name TEXT NOT NULL UNIQUE
            )
        """)

        connection.execute("""
            CREATE TABLE IF NOT EXISTS types (
                type_id INTEGER PRIMARY KEY,
                name TEXT NOT NULL UNIQUE
            )
        """)

        connection.executemany(
            """
            INSERT INTO types (name)
            VALUES (?)
            ON CONFLICT(name) DO NOTHING
            """,
            [("Manga",), ("Manhwa",), ("Manhua",)]
        )

        connection.execute("""
            CREATE TABLE IF NOT EXISTS statuses (
                status_id INTEGER PRIMARY KEY,
                name TEXT NOT NULL UNIQUE
            )
        """)

        connection.execute("""
            CREATE TABLE IF NOT EXISTS domains (
                domain_id INTEGER PRIMARY KEY,
                domain_name TEXT NOT NULL UNIQUE,
                base_url TEXT NOT NULL
            )
        """)

        connection.execute("""
            CREATE TABLE IF NOT EXISTS works (
                work_id INTEGER PRIMARY KEY AUTOINCREMENT,
                title TEXT NOT NULL,
                authors TEXT NOT NULL DEFAULT '[]',
                description TEXT,
                release_year INTEGER CHECK(release_year > 0),
                total_chapters INTEGER CHECK(total_chapters >= 0),
                status_id INTEGER NOT NULL,
                type_id INTEGER,

                FOREIGN KEY (status_id) REFERENCES statuses(status_id),
                FOREIGN KEY (type_id) REFERENCES types(type_id)
            )
        """)

        work_columns = {
            row["name"]
            for row in connection.execute("PRAGMA table_info(works)")
        }
        if "authors" not in work_columns:
            connection.execute(
                "ALTER TABLE works ADD COLUMN authors TEXT NOT NULL DEFAULT '[]'"
            )

        connection.execute("""
            CREATE TABLE IF NOT EXISTS work_genres (
                work_id INTEGER NOT NULL,
                genre_id INTEGER NOT NULL,

                PRIMARY KEY (work_id, genre_id),

                FOREIGN KEY (work_id) REFERENCES works(work_id) ON DELETE CASCADE,
                FOREIGN KEY (genre_id) REFERENCES genres(genre_id) ON DELETE CASCADE
            )
        """)

        connection.execute("""
            CREATE TABLE IF NOT EXISTS sources (
                source_id INTEGER PRIMARY KEY,
                work_id INTEGER NOT NULL,
                domain_id INTEGER NOT NULL,
                page_url TEXT NOT NULL UNIQUE,

                FOREIGN KEY (work_id) REFERENCES works(work_id) ON DELETE CASCADE,
                FOREIGN KEY (domain_id) REFERENCES domains(domain_id)
            )
        """)

        connection.execute("""
            CREATE TABLE IF NOT EXISTS domain_safety_reports (
                report_id INTEGER PRIMARY KEY,
                domain_id INTEGER NOT NULL,

                verdict TEXT NOT NULL
                    CHECK(verdict IN (
                        'no_known_threats',
                        'suspicious',
                        'malicious',
                        'unknown'
                    )),

                report_data TEXT,
                checked_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                expires_at TEXT,

                FOREIGN KEY (domain_id) REFERENCES domains(domain_id) ON DELETE CASCADE
            )
        """)

        connection.execute("""
            CREATE TABLE IF NOT EXISTS url_safety_reports (
                report_id INTEGER PRIMARY KEY,

                url TEXT NOT NULL UNIQUE,

                verdict TEXT NOT NULL
                    CHECK(verdict IN (
                        'no_known_threats',
                        'suspicious',
                        'malicious',
                        'unknown'
                    )),

                report_data TEXT,

                checked_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,

                expires_at TEXT
            )
        """)

        connection.execute("""
            CREATE TABLE IF NOT EXISTS reputation_jobs (
                job_id INTEGER PRIMARY KEY,

                url TEXT NOT NULL,

                operation TEXT NOT NULL
                    CHECK(operation IN (
                        'check_reports',
                        'submit_url',
                        'poll_analysis'
                    )),

                analysis_id TEXT,

                status TEXT NOT NULL DEFAULT 'pending'
                    CHECK(status IN (
                        'pending',
                        'processing',
                        'completed',
                        'failed'
                    )),

                attempts INTEGER NOT NULL DEFAULT 0
                    CHECK(attempts >= 0),

                max_attempts INTEGER NOT NULL DEFAULT 5
                    CHECK(max_attempts > 0),

                poll_attempts INTEGER NOT NULL DEFAULT 0
                    CHECK(poll_attempts >= 0),

                max_poll_attempts INTEGER NOT NULL DEFAULT 10
                    CHECK(max_poll_attempts > 0),

                processing_started_at TEXT,

                next_retry_at TEXT,

                last_error TEXT,

                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
            )
        """)

        connection.execute("""
            CREATE TABLE IF NOT EXISTS discovery_jobs (
                job_id TEXT PRIMARY KEY,
                search_title TEXT NOT NULL,
                status TEXT NOT NULL DEFAULT 'pending'
                    CHECK(status IN ('pending', 'processing', 'completed', 'failed')),
                attempts INTEGER NOT NULL DEFAULT 0 CHECK(attempts >= 0),
                max_attempts INTEGER NOT NULL DEFAULT 3 CHECK(max_attempts > 0),
                result_data TEXT,
                last_error TEXT,
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                processing_started_at TEXT,
                completed_at TEXT
            )
        """)

        # INDEXES
        connection.execute("""
            CREATE INDEX IF NOT EXISTS idx_domain_reports_domain
            ON domain_safety_reports(domain_id, checked_at)
        """)

        connection.execute("""
            CREATE INDEX IF NOT EXISTS idx_reputation_jobs_due
            ON reputation_jobs(status, next_retry_at)
        """)

        connection.execute("""
            CREATE INDEX IF NOT EXISTS idx_reputation_jobs_processing
            ON reputation_jobs(status, processing_started_at)
        """)

        connection.execute("""
            CREATE INDEX IF NOT EXISTS idx_discovery_jobs_pending
            ON discovery_jobs(status, created_at)
        """)

        connection.execute("""
            CREATE INDEX IF NOT EXISTS idx_discovery_jobs_processing
            ON discovery_jobs(status, processing_started_at)
        """)

        connection.execute("""
            CREATE UNIQUE INDEX IF NOT EXISTS idx_active_reputation_jobs
            ON reputation_jobs(url)
            WHERE status IN ('pending', 'processing')
        """)


# Lookup and domain helpers

def add_genre(name):
    name = name.strip()

    with _connection() as connection:
        connection.execute(
            """
            INSERT INTO genres (name)
            VALUES (?)
            ON CONFLICT(name) DO NOTHING
            """,
            (name,)
        )

        row = connection.execute(
            "SELECT genre_id FROM genres WHERE name = ?",
            (name,)
        ).fetchone()

        return row["genre_id"]


def add_status(name):
    name = name.strip()

    with _connection() as connection:
        connection.execute(
            """
            INSERT INTO statuses (name)
            VALUES (?)
            ON CONFLICT(name) DO NOTHING
            """,
            (name,)
        )

        row = connection.execute(
            "SELECT status_id FROM statuses WHERE name = ?",
            (name,)
        ).fetchone()

        return row["status_id"]


def add_types(name):
    name = name.strip()

    with _connection() as connection:
        connection.execute(
            """
            INSERT INTO types (name)
            VALUES (?)
            ON CONFLICT(name) DO NOTHING
            """,
            (name,)
        )

        row = connection.execute(
            "SELECT type_id FROM types WHERE name = ?",
            (name,)
        ).fetchone()

        return row["type_id"]


def get_all_genres():
    with _connection() as connection:
        cursor = connection.execute("""
            SELECT name FROM genres
            ORDER BY name
        """)

        return [row["name"] for row in cursor.fetchall()]


def get_all_types():
    with _connection() as connection:
        cursor = connection.execute("""
            SELECT name FROM types
            ORDER BY name
        """)

        return [row["name"] for row in cursor.fetchall()]


def get_all_statuses():
    with _connection() as connection:
        cursor = connection.execute("""
            SELECT name FROM statuses
            ORDER BY name
        """)

        return [row["name"] for row in cursor.fetchall()]


def add_domain(name, url):
    name = name.strip().lower()

    with _connection() as connection:
        connection.execute(
            """
            INSERT INTO domains (domain_name, base_url)
            VALUES (?, ?)
            ON CONFLICT(domain_name) DO NOTHING
            """,
            (name, url)
        )

        row = connection.execute(
            """
            SELECT domain_id
            FROM domains
            WHERE domain_name = ?
            """,
            (name,)
        ).fetchone()

        return row["domain_id"]


def get_domain_by_name(domain_name):
    with _connection() as connection:
        cursor = connection.execute("""
            SELECT *
            FROM domains
            WHERE domain_name = ?
        """, (domain_name,))

        return cursor.fetchone()


def get_or_create_domain(domain_name, url=None):

    domain_name = domain_name.strip().lower()

    domain = get_domain_by_name(domain_name)

    if domain is not None:
        return domain

    if not url:
        raise ValueError("URL is required for a new domain")

    add_domain(domain_name, url)

    return get_domain_by_name(domain_name)


def delete_genre(genre_id):
    with _connection() as connection:
        connection.execute(
            "DELETE FROM genres WHERE genre_id = ?",
            (genre_id,)
        )


def delete_status(status_id):
    with _connection() as connection:
        connection.execute(
            "DELETE FROM statuses WHERE status_id = ?",
            (status_id,)
        )


def delete_type(type_id):
    with _connection() as connection:
        connection.execute(
            "DELETE FROM types WHERE type_id = ?",
            (type_id,)
        )


def delete_domain(domain_id):
    with _connection() as connection:
        connection.execute(
            "DELETE FROM domains WHERE domain_id = ?",
            (domain_id,)
        )


# Work and source helpers

def add_work(
    title,
    description,
    release_year,
    total_chapters,
    status_id,
    type_id,
    authors=None,
):
    with _connection() as connection:
        cursor = connection.execute(
            """
            INSERT INTO works
            (title, authors, description, release_year, total_chapters, status_id, type_id)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (
                title,
                serialize_report(authors or []),
                description,
                release_year,
                total_chapters,
                status_id,
                type_id,
            ),
        )
        return cursor.lastrowid


def get_work_by_title_and_authors(title, authors):
    normalized_authors = sorted({author.strip().casefold() for author in authors})

    with _connection() as connection:
        rows = connection.execute(
            """
            SELECT *
            FROM works
            WHERE title = ? COLLATE NOCASE
            ORDER BY work_id
            """,
            (title.strip(),),
        ).fetchall()

        for row in rows:
            work = dict(row)
            stored_authors = deserialize_report(work["authors"]) or []
            work["authors"] = stored_authors
            stored_authors = sorted(
                {author.strip().casefold() for author in stored_authors}
            )
            if stored_authors == normalized_authors:
                return work

    return None


def update_work(
    work_id,
    description=None,
    release_year=None,
    type_id=None,
    status_id=None,
    total_chapters=None,
    authors=None,
):

    query = """
        UPDATE works
        SET
            description = CASE
                WHEN description IS NULL OR TRIM(description) = ''
                THEN NULLIF(TRIM(?), '')
                ELSE description
            END,

            release_year = COALESCE(release_year, ?),
            type_id = COALESCE(type_id, ?),
            status_id = COALESCE(?, status_id),
            total_chapters = COALESCE(?, total_chapters),
            authors = CASE
                WHEN authors IS NULL OR authors = '[]' THEN COALESCE(?, authors)
                ELSE authors
            END

        WHERE work_id = ?;
    """

    with _connection() as connection:
        cursor = connection.execute(query,
            (
                description,
                release_year,
                type_id,
                status_id,
                total_chapters,
                serialize_report(authors) if authors else None,
                work_id
            )
        )

    return cursor.rowcount == 1


def add_work_genre(work_id, genre_id):
    with _connection() as connection:
        connection.execute(
            """
            INSERT INTO work_genres (work_id, genre_id)
            VALUES (?, ?)
            ON CONFLICT(work_id, genre_id) DO NOTHING
            """,
            (work_id, genre_id)
        )


def add_work_genres(work_id, genres):
    with _connection() as connection:
        # List of string
        for genre in genres:
            genre = genre.strip()

            connection.execute(
                "INSERT OR IGNORE INTO genres (name) VALUES (?)",
                (genre,)
            )

            row = connection.execute(
                "SELECT genre_id FROM genres WHERE name = ?",
                (genre,)
            ).fetchone()

            connection.execute(
                """
                INSERT OR IGNORE INTO work_genres (work_id, genre_id)
                VALUES (?, ?)
                """,
                (work_id, row["genre_id"])
            )

    return


def add_source(work_id, domain_id, page_url):
    with _connection() as connection:

        cursor = connection.execute(
            """
            INSERT INTO sources (work_id, domain_id, page_url)
            VALUES (?, ?, ?)
            ON CONFLICT(page_url) DO NOTHING
            """,
            (work_id, domain_id, page_url)
        )

        row = connection.execute(
            """
            SELECT source_id, work_id, domain_id
            FROM sources
            WHERE page_url = ?
            """,
            (page_url,)
        ).fetchone()

        if row["work_id"] != work_id or row["domain_id"] != domain_id:
            raise ValueError(
                f"Source URL already belongs to another work or domain: {page_url}"
            )

        return row["source_id"]


def get_source_by_url(url):
    with _connection() as connection:
        cursor = connection.execute("""
            SELECT *
            FROM sources
            WHERE page_url = ?
        """, (url,))

        return cursor.fetchone()


def get_or_create_source(work_id, domain_id, page_url):

    source = get_source_by_url(page_url)

    # Source already exists
    if source is not None:

        # Check for conflicting associations
        if source["work_id"] != work_id or source["domain_id"] != domain_id:
            raise ValueError("Source URL already belongs to another work or domain")

        return source["source_id"]

    # Source doesn't exist, create it
    return add_source(work_id, domain_id, page_url)


def get_work_by_id(work_id):
    with _connection() as connection:
        cursor = connection.execute("""
            SELECT
                w.*,
                s.name AS status,
                t.name AS type
            FROM works AS w
            JOIN statuses AS s ON w.status_id = s.status_id
            LEFT JOIN types AS t ON w.type_id = t.type_id
            WHERE w.work_id = ?
        """, (work_id,))

        row = cursor.fetchone()
        if row is None:
            return None

        work = dict(row)
        work["authors"] = deserialize_report(work["authors"]) or []
        return work


def get_work_sources(work_id):
    with _connection() as connection:
        cursor = connection.execute("""
            SELECT d.domain_name, d.base_url, s.page_url
            FROM sources AS s
            JOIN domains AS d ON s.domain_id = d.domain_id
            WHERE s.work_id = ?
            ORDER BY d.domain_name, s.page_url
        """, (work_id,))
        return cursor.fetchall()


def get_work_genres(work_id):
    with _connection() as connection:
        cursor = connection.execute("""
            SELECT g.name
            FROM work_genres AS wg
            JOIN genres AS g ON wg.genre_id = g.genre_id
            WHERE wg.work_id = ?
        """, (work_id,))

        return [row["name"] for row in cursor.fetchall()]


def get_full_work_details(work_id):
    work = get_work_by_id(work_id)

    if work is None:
        return None

    details = dict(work)
    details["genres"] = get_work_genres(work_id)
    details["sources"] = get_work_sources(work_id)

    return details


def delete_work(work_id):
    with _connection() as connection:
        connection.execute(
            "DELETE FROM works WHERE work_id = ?",
            (work_id,)
        )


def delete_work_genre(work_id, genre_id):
    with _connection() as connection:
        connection.execute(
            """
            DELETE FROM work_genres
            WHERE work_id = ? AND genre_id = ?
            """,
            (work_id, genre_id)
        )


def delete_source(source_id):
    with _connection() as connection:
        connection.execute(
            "DELETE FROM sources WHERE source_id = ?",
            (source_id,)
        )


# Reputation report helpers

def add_domain_safety_report(domain_id, verdict, report_data=None, expires_at=None):
    report_data = serialize_report(report_data)

    with _connection() as connection:
        cursor = connection.execute(
            """
            INSERT INTO domain_safety_reports
            (domain_id, verdict, report_data, expires_at)
            VALUES (?, ?, ?, ?)
            """,
            (domain_id, verdict, report_data, expires_at)
        )

        return cursor.lastrowid


def get_domain_safety_report(domain_id):
    with _connection() as connection:
        cursor = connection.execute("""
            SELECT *
            FROM domain_safety_reports
            WHERE domain_id = ?
            ORDER BY checked_at DESC, report_id DESC
            LIMIT 1
        """, (domain_id,))

        row = cursor.fetchone()

        if row is None:
            return None

        report = dict(row)
        report["report_data"] = deserialize_report(report["report_data"])

        return report


def save_url_safety_report(url, verdict, report_data, expires_at):
    with _connection() as connection:
        connection.execute("""
            INSERT INTO url_safety_reports
                (url, verdict, report_data, checked_at, expires_at)
            VALUES (?, ?, ?, ?, ?)

            ON CONFLICT(url) DO UPDATE SET
                verdict = excluded.verdict,
                report_data = excluded.report_data,
                checked_at = excluded.checked_at,
                expires_at = excluded.expires_at
        """, (
            url,
            verdict,
            serialize_report(report_data),
            utc_now(),
            expires_at
        ))

        row = connection.execute("""
            SELECT report_id
            FROM url_safety_reports
            WHERE url = ?
        """, (url,)).fetchone()

        return row["report_id"]


def get_url_safety_report(url):
    with _connection() as connection:
        row = connection.execute("""
            SELECT *
            FROM url_safety_reports
            WHERE url = ?
        """, (url,)).fetchone()

        if row is None:
            return None

        report = dict(row)
        report["report_data"] = deserialize_report(
            report["report_data"]
        )

        return report


def delete_domain_safety_report(report_id):
    with _connection() as connection:
        connection.execute(
            "DELETE FROM domain_safety_reports WHERE report_id = ?",
            (report_id,)
        )


# Discovery job helpers

def create_discovery_job(search_title):
    if not isinstance(search_title, str) or not search_title.strip():
        raise ValueError("search_title must be a non-empty string")

    job_id = uuid.uuid4().hex
    with _connection() as connection:
        connection.execute(
            "INSERT INTO discovery_jobs (job_id, search_title) VALUES (?, ?)",
            (job_id, search_title.strip()),
        )

    return job_id


def get_discovery_job(job_id):
    with _connection() as connection:
        row = connection.execute(
            "SELECT * FROM discovery_jobs WHERE job_id = ?",
            (job_id,),
        ).fetchone()

    if row is None:
        return None

    job = dict(row)
    job["results"] = deserialize_report(job.pop("result_data"))
    return job


def get_pending_discovery_jobs(limit=5):
    with _connection() as connection:
        rows = connection.execute(
            """
            SELECT job_id
            FROM discovery_jobs
            WHERE status = 'pending'
            ORDER BY created_at, job_id
            LIMIT ?
            """,
            (limit,),
        ).fetchall()

    return [row["job_id"] for row in rows]


def claim_discovery_job(job_id):
    now = utc_now()
    with _connection() as connection:
        cursor = connection.execute(
            """
            UPDATE discovery_jobs
            SET status = 'processing', processing_started_at = ?,
                attempts = attempts + 1
            WHERE job_id = ? AND status = 'pending'
              AND attempts < max_attempts
            """,
            (now, job_id),
        )
        if cursor.rowcount != 1:
            return None

        row = connection.execute(
            "SELECT * FROM discovery_jobs WHERE job_id = ?",
            (job_id,),
        ).fetchone()
        return dict(row)


def complete_discovery_job(job_id, results):
    with _connection() as connection:
        cursor = connection.execute(
            """
            UPDATE discovery_jobs
            SET status = 'completed', result_data = ?, last_error = NULL,
                processing_started_at = NULL, completed_at = ?
            WHERE job_id = ? AND status = 'processing'
            """,
            (serialize_report(results), utc_now(), job_id),
        )
        return cursor.rowcount == 1


def fail_discovery_job(job_id, error):
    if not isinstance(error, str) or not error.strip():
        raise ValueError("error must be a non-empty string")

    with _connection() as connection:
        cursor = connection.execute(
            """
            UPDATE discovery_jobs
            SET status = 'failed', last_error = ?, processing_started_at = NULL,
                completed_at = ?
            WHERE job_id = ? AND status = 'processing'
            """,
            (error.strip()[:1000], utc_now(), job_id),
        )
        return cursor.rowcount == 1


def recover_stale_discovery_jobs(processing_timeout_seconds=900):
    if (
        isinstance(processing_timeout_seconds, bool)
        or not isinstance(processing_timeout_seconds, int)
        or processing_timeout_seconds < 1
    ):
        raise ValueError("processing_timeout_seconds must be a positive integer")

    cutoff = (
        datetime.now(timezone.utc) - timedelta(seconds=processing_timeout_seconds)
    ).strftime("%Y-%m-%d %H:%M:%S")

    with _connection() as connection:
        cursor = connection.execute(
            """
            UPDATE discovery_jobs
            SET status = CASE
                    WHEN attempts >= max_attempts THEN 'failed'
                    ELSE 'pending'
                END,
                processing_started_at = NULL,
                completed_at = CASE
                    WHEN attempts >= max_attempts THEN ?
                    ELSE completed_at
                END,
                last_error = CASE
                    WHEN attempts >= max_attempts
                    THEN 'Discovery worker stopped repeatedly'
                    ELSE 'Previous discovery worker stopped unexpectedly'
                END
            WHERE status = 'processing'
              AND processing_started_at <= ?
            """,
            (utc_now(), cutoff),
        )
        return cursor.rowcount


# Reputation job helpers

def create_reputation_job(
    url,
    operation="check_reports",
    max_attempts=5,
    max_poll_attempts=10,
):
    if (
        isinstance(max_attempts, bool)
        or not isinstance(max_attempts, int)
        or max_attempts < 1
    ):
        raise ValueError("max_attempts must be a positive integer")

    if (
        isinstance(max_poll_attempts, bool)
        or not isinstance(max_poll_attempts, int)
        or max_poll_attempts < 1
    ):
        raise ValueError("max_poll_attempts must be a positive integer")

    with _connection() as connection:
        cursor = connection.execute("""
            INSERT INTO reputation_jobs
                (url, operation, max_attempts, max_poll_attempts)
            VALUES (?, ?, ?, ?)
            ON CONFLICT(url)
            WHERE status IN ('pending', 'processing')
            DO NOTHING
        """, (url, operation, max_attempts, max_poll_attempts))

        # A successful insert creates a new job, even if terminal jobs for
        # this URL already exist.
        if cursor.rowcount == 1:
            return cursor.lastrowid

        row = connection.execute("""
            SELECT job_id
            FROM reputation_jobs
            WHERE url = ?
              AND status IN ('pending', 'processing')
        """, (url,)).fetchone()

        # The insert was ignored because an active job already exists.
        return row["job_id"] if row is not None else None


def get_reputation_job(job_id):
    with _connection() as connection:
        row = connection.execute("""
            SELECT *
            FROM reputation_jobs
            WHERE job_id = ?
        """, (job_id,)).fetchone()

        return dict(row) if row is not None else None


def get_pending_jobs(limit=20):
    with _connection() as connection:
        rows = connection.execute("""
            SELECT *
            FROM reputation_jobs
            WHERE status = 'pending'
              AND (
                  next_retry_at IS NULL
                  OR next_retry_at <= ?
              )
            ORDER BY created_at ASC, job_id ASC
            LIMIT ?
        """, (utc_now(), limit)).fetchall()

        return [dict(row) for row in rows]


def update_reputation_job(job_id, operation, analysis_id=None):
    with _connection() as connection:
        cursor = connection.execute("""
            UPDATE reputation_jobs
            SET
                operation = ?,
                analysis_id = COALESCE(?, analysis_id)
            WHERE job_id = ?
              AND status IN ('pending', 'processing')
        """, (
            operation,
            analysis_id,
            job_id
        ))

        return cursor.rowcount == 1


def claim_reputation_job(job_id):
    now = utc_now()

    with _connection() as connection:
        cursor = connection.execute("""
            UPDATE reputation_jobs
            SET
                status = 'processing',
                poll_attempts = poll_attempts + CASE
                    WHEN operation = 'poll_analysis' THEN 1
                    ELSE 0
                END,
                processing_started_at = ?,
                next_retry_at = NULL
            WHERE job_id = ?
              AND status = 'pending'
              AND attempts < max_attempts
              AND (
                  operation != 'poll_analysis'
                  OR poll_attempts < max_poll_attempts
              )
              AND (
                  next_retry_at IS NULL
                  OR next_retry_at <= ?
              )
        """, (now, job_id, now))

        if cursor.rowcount != 1:
            return None

        row = connection.execute("""
            SELECT *
            FROM reputation_jobs
            WHERE job_id = ?
        """, (job_id,)).fetchone()

        return dict(row)


def schedule_analysis_poll(job_id, analysis_id, next_poll_at):
    if not isinstance(analysis_id, str) or not analysis_id.strip():
        raise ValueError("analysis_id must be a non-empty string")

    if not isinstance(next_poll_at, str) or not next_poll_at.strip():
        raise ValueError("next_poll_at must be a non-empty string")

    try:
        datetime.strptime(next_poll_at, "%Y-%m-%d %H:%M:%S")
    except ValueError as exc:
        raise ValueError(
            "next_poll_at must use YYYY-MM-DD HH:MM:SS format"
        ) from exc

    with _connection() as connection:
        cursor = connection.execute("""
            UPDATE reputation_jobs
            SET
                operation = 'poll_analysis',
                analysis_id = ?,
                status = CASE
                    WHEN poll_attempts >= max_poll_attempts THEN 'failed'
                    ELSE 'pending'
                END,
                next_retry_at = CASE
                    WHEN poll_attempts >= max_poll_attempts THEN NULL
                    ELSE ?
                END,
                last_error = CASE
                    WHEN poll_attempts >= max_poll_attempts
                    THEN 'Maximum analysis polls reached before completion'
                    ELSE NULL
                END,
                processing_started_at = NULL
            WHERE job_id = ?
              AND status = 'processing'
        """, (analysis_id.strip(), next_poll_at, job_id))

        return cursor.rowcount == 1


def recover_stale_reputation_jobs(processing_timeout_seconds=300):
    if (
        isinstance(processing_timeout_seconds, bool)
        or not isinstance(processing_timeout_seconds, int)
        or processing_timeout_seconds < 1
    ):
        raise ValueError("processing_timeout_seconds must be a positive integer")

    now = datetime.now(timezone.utc)
    cutoff = (now - timedelta(seconds=processing_timeout_seconds)).strftime(
        "%Y-%m-%d %H:%M:%S"
    )
    now = now.strftime("%Y-%m-%d %H:%M:%S")

    with _connection() as connection:
        cursor = connection.execute("""
            UPDATE reputation_jobs
            SET
                attempts = attempts + 1,
                status = CASE
                    WHEN attempts + 1 >= max_attempts
                      OR (
                          operation = 'poll_analysis'
                          AND poll_attempts >= max_poll_attempts
                      ) THEN 'failed'
                    ELSE 'pending'
                END,
                last_error = CASE
                    WHEN attempts + 1 >= max_attempts
                    THEN 'Processing timed out; maximum attempts reached'
                    WHEN operation = 'poll_analysis'
                      AND poll_attempts >= max_poll_attempts
                    THEN 'Maximum analysis polls reached before completion'
                    ELSE 'Processing timed out; retry scheduled'
                END,
                next_retry_at = CASE
                    WHEN attempts + 1 >= max_attempts
                      OR (
                          operation = 'poll_analysis'
                          AND poll_attempts >= max_poll_attempts
                      ) THEN NULL
                    ELSE ?
                END,
                processing_started_at = NULL
            WHERE status = 'processing'
              AND processing_started_at IS NOT NULL
              AND processing_started_at <= ?
        """, (now, cutoff))

        return cursor.rowcount


def schedule_retry(job_id, error, next_retry_at):
    if not isinstance(error, str) or not error.strip():
        raise ValueError("error must be a non-empty string")

    if not isinstance(next_retry_at, str) or not next_retry_at.strip():
        raise ValueError("next_retry_at must be a non-empty string")

    # Keep timestamps compatible with utc_now() and get_pending_jobs().
    try:
        datetime.strptime(next_retry_at, "%Y-%m-%d %H:%M:%S")
    except ValueError as exc:
        raise ValueError(
            "next_retry_at must use YYYY-MM-DD HH:MM:SS format"
        ) from exc

    with _connection() as connection:
        cursor = connection.execute("""
            UPDATE reputation_jobs
            SET
                attempts = attempts + 1,
                status = CASE
                    WHEN attempts + 1 >= max_attempts THEN 'failed'
                    ELSE 'pending'
                END,
                last_error = ?,
                next_retry_at = CASE
                    WHEN attempts + 1 >= max_attempts THEN NULL
                    ELSE ?
                END,
                processing_started_at = NULL
            WHERE job_id = ?
              AND status = 'processing'
        """, (error.strip(), next_retry_at, job_id))

        return cursor.rowcount == 1


def complete_reputation_job(job_id):
    with _connection() as connection:
        cursor = connection.execute("""
            UPDATE reputation_jobs
            SET
                status = 'completed',
                last_error = NULL,
                next_retry_at = NULL,
                processing_started_at = NULL
            WHERE job_id = ?
              AND status = 'processing'
        """, (job_id,))

        return cursor.rowcount == 1


def fail_reputation_job(job_id, error):
    if not isinstance(error, str) or not error.strip():
        raise ValueError("error must be a non-empty string")

    with _connection() as connection:
        cursor = connection.execute("""
            UPDATE reputation_jobs
            SET
                status = 'failed',
                last_error = ?,
                next_retry_at = NULL,
                processing_started_at = NULL
            WHERE job_id = ?
              AND status = 'processing'
        """, (error.strip(), job_id))

        return cursor.rowcount == 1


# Work search and serialization helpers

def filter_works(title=None, genre=None, work_type=None, status=None, page=1, limit=PAGE_LIMIT):
    query = """
        SELECT DISTINCT w.*
        FROM works AS w
        LEFT JOIN work_genres AS wg ON w.work_id = wg.work_id
        LEFT JOIN genres AS g ON wg.genre_id = g.genre_id
        LEFT JOIN types AS t ON w.type_id = t.type_id
        LEFT JOIN statuses AS s ON w.status_id = s.status_id
        WHERE 1=1
    """

    params = []

    if title:
        query += " AND w.title LIKE ?"
        params.append(f"%{title}%")

    if genre:
        query += " AND g.name = ?"
        params.append(genre)

    if work_type:
        query += " AND t.name = ?"
        params.append(work_type)

    if status:
        query += " AND s.name = ?"
        params.append(status)

    count_query = f"""
        SELECT COUNT(*)
        FROM ({query}) AS filtered_works
    """
    offset = (page - 1) * limit
    query += " ORDER BY w.work_id ASC LIMIT ? OFFSET ?"

    with _connection() as connection:
        # Get total number of matching entries
        total = connection.execute(
            count_query, params
        ).fetchone()[0]

        # Filter out according to page limit
        cursor = connection.execute(
            query, params + [limit, offset]
        )

        works = [dict(row) for row in cursor.fetchall()]
        for work in works:
            work["authors"] = deserialize_report(work["authors"]) or []

    return {
        "results": works,
        "total": total,
        "page": page,
        "limit": limit,
        "total_pages": (total + limit - 1) // limit
    }


def utc_now():
    return datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S")


def serialize_report(report):
    if report is None:
        return None

    return json.dumps(report)


def deserialize_report(report):
    if report is None:
        return None

    return json.loads(report)
