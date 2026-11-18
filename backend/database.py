import sqlite3
import json
from contextlib import contextmanager
from datetime import datetime, timezone

DATABASE_NAME = "manga_finder.db"
PAGE_LIMIT = 20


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
                description TEXT,
                release_year INTEGER CHECK(release_year > 0),
                total_chapters INTEGER CHECK(total_chapters >= 0),
                status_id INTEGER NOT NULL,
                type_id INTEGER,

                FOREIGN KEY (status_id) REFERENCES statuses(status_id),
                FOREIGN KEY (type_id) REFERENCES types(type_id)
            )
        """)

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

                next_retry_at TEXT,

                last_error TEXT,

                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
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
            CREATE UNIQUE INDEX IF NOT EXISTS idx_active_reputation_jobs
            ON reputation_jobs(url)
            WHERE status IN ('pending', 'processing')
        """)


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


def add_work(title, description, release_year, total_chapters, status_id, type_id):
    with _connection() as connection:
        cursor = connection.execute(
            """
            INSERT INTO works
            (title, description, release_year, total_chapters, status_id, type_id)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (title, description, release_year, total_chapters, status_id, type_id)
        )
        return cursor.lastrowid


def add_work_genre(work_id, genre_id):
    with _connection() as connection:
        connection.execute(
            """
            INSERT INTO work_genres (work_id, genre_id)
            VALUES (?, ?)
            """,
            (work_id, genre_id)
        )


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


def add_domain_safety_report(domain_id, verdict, report_data=None):
    report_data = serialize_report(report_data)

    with _connection() as connection:
        cursor = connection.execute(
            """
            INSERT INTO domain_safety_reports
            (domain_id, verdict, report_data)
            VALUES (?, ?, ?)
            """,
            (domain_id, verdict, report_data)
        )

        return cursor.lastrowid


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


def delete_domain_safety_report(report_id):
    with _connection() as connection:
        connection.execute(
            "DELETE FROM domain_safety_reports WHERE report_id = ?",
            (report_id,)
        )


def get_work_by_id(work_id):
    with _connection() as connection:
        cursor = connection.execute("""
            SELECT
                w.*,
                s.name AS status,
                t.name AS type
            FROM works AS w
            JOIN statuses AS s ON w.status_id = s.status_id
            JOIN types AS t ON w.type_id = t.type_id
            WHERE w.work_id = ?
        """, (work_id,))

        return cursor.fetchone()


def get_work_sources(work_id):
    with _connection() as connection:
        cursor = connection.execute("""
            SELECT d.domain_name, d.base_url, s.page_url
            FROM sources AS s
            JOIN domains AS d ON s.domain_id = d.domain_id
            WHERE s.work_id = ?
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


def update_work(work_id, description=None, release_year=None, type_id=None, status_id=None, total_chapters=None):
    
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
            total_chapters = COALESCE(?, total_chapters)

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
                work_id
            )    
        )

    return cursor.rowcount == 1 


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


def create_reputation_job(url, operation="check_reports"):
    with _connection() as connection:
        connection.execute("""
            INSERT INTO reputation_jobs (url, operation)
            VALUES (?, ?)
            ON CONFLICT DO NOTHING
        """, (url, operation))

        row = connection.execute("""
            SELECT job_id
            FROM reputation_jobs
            WHERE url = ?
              AND status IN ('pending', 'processing')
            ORDER BY job_id DESC
            LIMIT 1
        """, (url,)).fetchone()

        return row["job_id"]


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


