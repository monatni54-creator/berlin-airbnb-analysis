"""
create_database.py   (STEP 2)
Create the SQLite database with 4 connected tables and fill it with the clean data.

neighbourhoods 1 --- many listings
hosts          1 --- many listings
listings       1 --- many monthly_reviews
"""

import os
import sqlite3

import pandas as pd

from helpers import CLEAN_DIR, DB_PATH

# Parents first, children later: a FOREIGN KEY must point to a row that already exists
TABLES = ["neighbourhoods", "hosts", "listings", "monthly_reviews"]


def get_connection():
    """Open the database. SQLite checks foreign keys only if we ask for it."""
    conn = sqlite3.connect(DB_PATH)
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def create_tables(conn):
    """Create empty tables. Old tables are deleted first, so we can run the script many times."""
    cur = conn.cursor()

    for table in reversed(TABLES):   # children first when we delete
        cur.execute(f"DROP TABLE IF EXISTS {table}")

    cur.execute("""
        CREATE TABLE neighbourhoods (
            neighbourhood_id INTEGER PRIMARY KEY,
            neighbourhood    TEXT NOT NULL,
            district         TEXT NOT NULL
        )
    """)
    cur.execute("""
        CREATE TABLE hosts (
            host_id       INTEGER PRIMARY KEY,
            is_superhost  INTEGER NOT NULL,   -- 1 = yes, 0 = no
            years_as_host INTEGER,
            n_listings    INTEGER NOT NULL,   -- all listings of this host in Berlin
            host_type     TEXT NOT NULL
        )
    """)
    cur.execute("""
        CREATE TABLE listings (
            listing_id        INTEGER PRIMARY KEY,
            host_id           INTEGER NOT NULL,
            neighbourhood_id  INTEGER NOT NULL,
            room_type         TEXT NOT NULL,
            accommodates      INTEGER NOT NULL,
            bedrooms          REAL,
            beds              REAL,
            bathrooms         REAL,
            n_amenities       INTEGER,
            price             REAL NOT NULL,      -- EUR per night
            price_per_guest   REAL,
            minimum_nights    INTEGER,
            availability_365  INTEGER,
            reviews_last_year INTEGER,
            rating            REAL,               -- NULL = no reviews yet
            latitude          REAL,
            longitude         REAL,
            distance_km       REAL,
            nights_booked     INTEGER,            -- estimate
            revenue           REAL,               -- estimate, EUR per year
            is_active         INTEGER NOT NULL,
            FOREIGN KEY (host_id) REFERENCES hosts (host_id),
            FOREIGN KEY (neighbourhood_id) REFERENCES neighbourhoods (neighbourhood_id)
        )
    """)
    cur.execute("""
        CREATE TABLE monthly_reviews (
            listing_id INTEGER NOT NULL,
            month      TEXT NOT NULL,             -- "2026-08"
            n_reviews  INTEGER NOT NULL,
            PRIMARY KEY (listing_id, month),
            FOREIGN KEY (listing_id) REFERENCES listings (listing_id)
        )
    """)
    conn.commit()


def fill_tables(conn):
    """Load every clean CSV file into its table and check the number of rows."""
    cur = conn.cursor()
    for table in TABLES:
        df = pd.read_csv(os.path.join(CLEAN_DIR, f"{table}.csv"))
        df.to_sql(table, conn, if_exists="append", index=False)   # append = keep our CREATE TABLE

        cur.execute(f"SELECT COUNT(*) FROM {table}")
        n_rows = cur.fetchone()[0]
        status = "OK" if n_rows == len(df) else "ERROR"
        print(f"{table:<16} {n_rows:>7} rows  {status}")
    conn.commit()


def main():
    conn = get_connection()
    try:
        create_tables(conn)
        fill_tables(conn)
    finally:
        conn.close()   # runs always, also after an error
    print(f"Database saved as: {DB_PATH}")


if __name__ == "__main__":
    main()
