import sqlite3
from contextlib import contextmanager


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
                type_id INTEGER NOT NULL,

                FOREIGN KEY (status_id) REFERENCES statuses(status_id),
                FOREIGN KEY (type_id) REFERENCES types(type_id)
            )
        """)

        connection.execute("""
            CREATE TABLE IF NOT EXISTS work_genres (
                work_id INTEGER NOT NULL,
                genre_id INTEGER NOT NULL,

                PRIMARY KEY (work_id, genre_id),

                FOREIGN KEY (work_id) REFERENCES works(work_id),
                FOREIGN KEY (genre_id) REFERENCES genres(genre_id)
            )
        """)

        connection.execute("""
            CREATE TABLE IF NOT EXISTS sources (
                source_id INTEGER PRIMARY KEY,
                work_id INTEGER NOT NULL,
                domain_id INTEGER NOT NULL,
                page_url TEXT NOT NULL UNIQUE,

                FOREIGN KEY (work_id) REFERENCES works(work_id),
                FOREIGN KEY (domain_id) REFERENCES domains(domain_id)
            )
        """)

        connection.execute("""
            CREATE TABLE IF NOT EXISTS domain_safety_reports (
                report_id INTEGER PRIMARY KEY,
                domain_id INTEGER NOT NULL,
                verdict TEXT NOT NULL
                    CHECK(verdict IN ('no_known_threats', 'suspicious', 'malicious', 'unknown')),
                checked_at TEXT DEFAULT CURRENT_TIMESTAMP,
                evidence TEXT,

                FOREIGN KEY (domain_id) REFERENCES domains(domain_id)
            )
        """)


def add_genre(name):
    with _connection() as connection:
        connection.execute(
            "INSERT INTO genres (name) VALUES (?)",
            (name,)
        )


def add_status(name):
    with _connection() as connection:
        connection.execute(
            "INSERT INTO statuses (name) VALUES (?)",
            (name,)
        )


def add_types(name):
    with _connection() as connection:
        connection.execute(
            "INSERT INTO types (name) VALUES (?)",
            (name,)
        )


def add_domain(name, url):
    with _connection() as connection:
        connection.execute(
            "INSERT INTO domains (domain_name, base_url) VALUES (?, ?)",
            (name, url)
        )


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
            """,
            (work_id, domain_id, page_url)
        )
        return cursor.lastrowid


def add_domain_safety_report(domain_id, verdict, evidence=None):
    with _connection() as connection:
        cursor = connection.execute(
            """
            INSERT INTO domain_safety_reports
            (domain_id, verdict, evidence)
            VALUES (?, ?, ?)
            """,
            (domain_id, verdict, evidence)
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