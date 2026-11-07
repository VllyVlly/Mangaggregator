import sqlite3

def init_database():
    connection = sqlite3.connect("manga_finder.db")

    connection.execute("""
        CREATE TABLE IF NOT EXISTS works (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            title TEXT NOT NULL,
            description TEXT,
            release_year INTEGER CHECK(release_year > 0),
            total_chapters INTEGER CHECK(total_chapters > 0),
            status INTEGER NOT NULL,
            genre_id INTEGER NOT NULL,
            type_id INTEGER NOT NULL,
        )
    """)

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
    connection.commit()
    connection.close()