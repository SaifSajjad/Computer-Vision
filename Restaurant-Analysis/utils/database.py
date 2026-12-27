import sqlite3
import time

# SQLite is a database that lives in one file and comes with Python, so there is nothing to install.
# Every function below opens the file, does one thing and closes it again. That is slower than
# keeping it open, but it is simple and safe to use from the video thread and the web server at once.

DB_PATH = "restaurant.db"   # created the first time the server runs
MAX_POINTS = 1000           # the most points a graph is ever given


def now_text():
    # The current date and time as text, like "2026-10-11 14:03:22". Text sorts in time order
    # and is easy to read when you open the database in a viewer.
    return time.strftime("%Y-%m-%d %H:%M:%S")


def text_from(seconds_since_1970):
    return time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(seconds_since_1970))


def connect():
    db = sqlite3.connect(DB_PATH)
    db.row_factory = sqlite3.Row  # lets us turn each row into a dictionary: {"column": value, ...}
    return db


def create_tables():
    # Two tables. "IF NOT EXISTS" means this is safe to run every time the server starts.
    with connect() as db:
        # One row for every finished visit: guests sat down at a table and later left.
        db.execute("""
            CREATE TABLE IF NOT EXISTS visits (
                id         INTEGER PRIMARY KEY,
                table_name TEXT,
                started    TEXT,
                ended      TEXT,
                seconds    INTEGER,
                guests     INTEGER
            )""")
        # One row every few seconds: how busy the restaurant was at that moment.
        db.execute("""
            CREATE TABLE IF NOT EXISTS snapshots (
                id              INTEGER PRIMARY KEY,
                time            TEXT,
                occupied_tables INTEGER,
                guests          INTEGER
            )""")


def save_visit(table_name, seconds, guests):
    # The visit ended just now and lasted `seconds`, so it started that long ago.
    # The question marks are filled in by SQLite itself, which keeps odd characters in a name from breaking the command.
    ended = time.time()
    with connect() as db:
        db.execute("INSERT INTO visits (table_name, started, ended, seconds, guests) VALUES (?, ?, ?, ?, ?)",
                   (table_name, text_from(ended - seconds), text_from(ended), seconds, guests))


def save_snapshot(occupied_tables, guests):
    with connect() as db:
        db.execute("INSERT INTO snapshots (time, occupied_tables, guests) VALUES (?, ?, ?)",
                   (now_text(), occupied_tables, guests))


def read_visits(limit=50):
    # The newest visits first.
    with connect() as db:
        rows = db.execute("SELECT * FROM visits ORDER BY id DESC LIMIT ?", (limit,)).fetchall()
    return [dict(row) for row in rows]


def read_table_summary():
    # For every table: how many visits it had, and the average length and party size.
    # The database does the counting and averaging for us.
    with connect() as db:
        rows = db.execute("""
            SELECT table_name,
                   COUNT(*)               AS visits,
                   ROUND(AVG(seconds))    AS average_seconds,
                   ROUND(AVG(guests), 1)  AS average_guests,
                   MAX(seconds)           AS longest_seconds
            FROM visits
            GROUP BY table_name
            ORDER BY table_name""").fetchall()
    return [dict(row) for row in rows]


def read_snapshots(minutes=0):
    # The snapshots of the last `minutes` minutes, oldest first. 0 means everything.
    since = text_from(time.time() - minutes * 60) if minutes else ""
    with connect() as db:
        rows = db.execute("SELECT time, occupied_tables, guests FROM snapshots WHERE time >= ? ORDER BY id",
                          (since,)).fetchall()
    rows = [dict(row) for row in rows]

    # A graph cannot show more points than it has pixels, so for a long period keep every 2nd, 3rd, ... row.
    step = len(rows) // MAX_POINTS + 1
    return rows[::step]


def count_rows():
    with connect() as db:
        visits = db.execute("SELECT COUNT(*) FROM visits").fetchone()[0]
        snapshots = db.execute("SELECT COUNT(*) FROM snapshots").fetchone()[0]
    return {"visits": visits, "snapshots": snapshots}
