import sqlite3

def init_database():
    with sqlite3.connect("manga_finder.db") as connection:
        connection.execute("PRAGMA foreign_keys = ON")

        connection.execute("""
            CREATE TABLE IF NOT EXISTS genres (
                id INTEGER PRIMARY KEY,
                name TEXT NOT NULL UNIQUE
            )
        """)

        connection.execute("""
            CREATE TABLE IF NOT EXISTS types (
                id INTEGER PRIMARY KEY,
                name TEXT NOT NULL UNIQUE
            )
        """)

        connection.execute("""
            CREATE TABLE IF NOT EXISTS statuses (
                id INTEGER PRIMARY KEY,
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
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                title TEXT NOT NULL,
                description TEXT,
                release_year INTEGER CHECK(release_year > 0),
                total_chapters INTEGER CHECK(total_chapters >= 0),
                status_id INTEGER NOT NULL,
                type_id INTEGER NOT NULL,

                FOREIGN KEY (status_id) REFERENCES statuses(id),
                FOREIGN KEY (type_id) REFERENCES types(id)   
            )
        """)

        connection.execute("""
            CREATE TABLE IF NOT EXISTS work_genres (
                work_id INTEGER NOT NULL,
                genre_id INTEGER NOT NULL,

                PRIMARY KEY (work_id, genre_id),

                FOREIGN KEY (work_id) REFERENCES works(id),
                FOREIGN KEY (genre_id) REFERENCES genres(id) 
            )
        """)

        connection.execute("""
            CREATE TABLE IF NOT EXISTS sources (
                id INTEGER PRIMARY KEY,
                work_id INTEGER NOT NULL,
                domain_id INTEGER NOT NULL,
                page_url TEXT NOT NULL UNIQUE,

                FOREIGN KEY (work_id) REFERENCES works(id),
                FOREIGN KEY (domain_id) REFERENCES domains(domain_id)
            )
        """)

        connection.execute("""
            CREATE TABLE IF NOT EXISTS domain_safety_reports (
                id INTEGER PRIMARY KEY,
                domain_id INTEGER NOT NULL,
                verdict TEXT NOT NULL
                    CHECK(verdict IN ('no_known_threats', 'suspicious', 'malicious', 'unknown')),
                checked_at TEXT DEFAULT CURRENT_TIMESTAMP,
                evidence TEXT,

                FOREIGN KEY (domain_id) REFERENCES domains(domain_id)
            ) 
        """)


def add_genre(name):
    with sqlite3.connect("manga_finder.db") as connection:
        connection.execute(
            "INSERT INTO genres (name) VALUES (?)",
            (name,)
        )

def add_status(name):
    with sqlite3.connect("manga_finder.db") as connection:
        connection.execute(
            "INSERT INTO statuses (name) VALUES (?)",
            (name,)
        )

def add_types(name):
    with sqlite3.connect("manga_finder.db") as connection:
        connection.execute(
            "INSERT INTO types (name) VALUES (?)",
            (name,)
        )

def add_domain(name, url):
    with sqlite3.connect("manga_finder.db") as connection:
        connection.execute(
            "INSERT INTO domains (domain_name, base_url) VALUES (?, ?)",
            (name, url)
        )

def add_work(title, description, release_year, total_chapters, status_id, type_id):
    with sqlite3.connect("manga_finder.db") as connection:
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
    with sqlite3.connect("manga_finder.db") as connection:
        connection.execute(
            """
            INSERT INTO work_genres (work_id, genre_id)
            VALUES (?, ?)
            """,
            (work_id, genre_id)
        )


def add_source(work_id, domain_id, page_url):
    with sqlite3.connect("manga_finder.db") as connection:
        cursor = connection.execute(
            """
            INSERT INTO sources (work_id, domain_id, page_url)
            VALUES (?, ?, ?)
            """,
            (work_id, domain_id, page_url)
        )
        return cursor.lastrowid


def add_domain_safety_report(domain_id, verdict, evidence=None):
    with sqlite3.connect("manga_finder.db") as connection:
        cursor = connection.execute(
            """
            INSERT INTO domain_safety_reports
            (domain_id, verdict, evidence)
            VALUES (?, ?, ?)
            """,
            (domain_id, verdict, evidence)
        )
        return cursor.lastrowid