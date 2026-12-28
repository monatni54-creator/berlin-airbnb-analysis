"""
run_queries.py   (STEP 3)
Answer the research questions with SQL (JOIN, GROUP BY, HAVING, CASE WHEN, anti-join).
Every result is printed and saved to the folder results/.
"""

import os
import sqlite3

import pandas as pd

from helpers import BASE_DIR, DB_PATH

RESULTS_DIR = os.path.join(BASE_DIR, "results")


def query(sql, params=()):
    """Run a SELECT and return a DataFrame. Values go into the ? signs (safe)."""
    conn = sqlite3.connect(DB_PATH)
    try:
        return pd.read_sql_query(sql, conn, params=params)
    finally:
        conn.close()


# --- Q1) Which districts are the most expensive? (JOIN of 2 tables) ---
SQL_DISTRICTS = """
    SELECT n.district,
           COUNT(*)                         AS n_listings,
           ROUND(AVG(l.price), 1)           AS avg_price,
           ROUND(AVG(l.price_per_guest), 1) AS avg_price_per_guest,
           ROUND(AVG(l.distance_km), 1)     AS avg_distance_km
    FROM listings l
    JOIN neighbourhoods n ON l.neighbourhood_id = n.neighbourhood_id
    GROUP BY n.district
    ORDER BY avg_price_per_guest DESC
"""

# --- Q2) Do superhosts and professional hosts earn more? (JOIN + WHERE + GROUP BY) ---
SQL_HOSTS = """
    SELECT h.host_type,
           CASE WHEN h.is_superhost = 1 THEN 'Superhost' ELSE 'Other host' END AS host_status,
           COUNT(*)                       AS n_listings,
           ROUND(AVG(l.price), 1)         AS avg_price,
           ROUND(AVG(l.nights_booked), 1) AS avg_nights_booked,
           ROUND(AVG(l.revenue), 0)       AS avg_revenue
    FROM listings l
    JOIN hosts h ON l.host_id = h.host_id
    WHERE l.is_active = 1
    GROUP BY h.host_type, host_status
    ORDER BY avg_revenue DESC
"""

# --- Q3) Best neighbourhoods for an entire home (3 tables + HAVING + parameters) ---
SQL_TOP_NEIGHBOURHOODS = """
    SELECT n.district,
           n.neighbourhood,
           COUNT(*)                                             AS n_listings,
           ROUND(AVG(l.revenue), 0)                             AS avg_revenue,
           ROUND(100.0 * SUM(h.is_superhost) / COUNT(*), 1)     AS superhost_percent
    FROM listings l
    JOIN neighbourhoods n ON l.neighbourhood_id = n.neighbourhood_id
    JOIN hosts h          ON l.host_id = h.host_id
    WHERE l.is_active = 1
      AND l.room_type = ?
    GROUP BY n.neighbourhood_id
    HAVING COUNT(*) >= ?          -- small groups are not reliable
    ORDER BY avg_revenue DESC
    LIMIT 10
"""

# --- Q4) How does demand change during the year? (3 tables, one row per month) ---
SQL_MONTHS = """
    SELECT r.month,
           SUM(r.n_reviews)             AS n_reviews,
           COUNT(DISTINCT r.listing_id) AS n_reviewed_listings
    FROM monthly_reviews r
    JOIN listings l       ON r.listing_id = l.listing_id
    JOIN neighbourhoods n ON l.neighbourhood_id = n.neighbourhood_id
    GROUP BY r.month
    ORDER BY r.month
"""

# --- Q5) How much of the revenue belongs to each type of host? (subquery) ---
SQL_REVENUE_SHARE = """
    SELECT h.host_type,
           COUNT(DISTINCT h.host_id) AS n_hosts,
           COUNT(*)                  AS n_listings,
           ROUND(100.0 * SUM(l.revenue) / (SELECT SUM(revenue) FROM listings), 1) AS revenue_percent
    FROM listings l
    JOIN hosts h ON l.host_id = h.host_id
    GROUP BY h.host_type
    ORDER BY revenue_percent DESC
"""

# --- Q6) Listings without any review in 3 years, by room type (anti-join) ---
SQL_NO_REVIEWS = """
    SELECT l.room_type,
           COUNT(*) AS n_without_reviews
    FROM listings l
    LEFT JOIN monthly_reviews r ON l.listing_id = r.listing_id
    WHERE r.listing_id IS NULL
    GROUP BY l.room_type
    ORDER BY n_without_reviews DESC
"""


def main():
    os.makedirs(RESULTS_DIR, exist_ok=True)
    results = {
        "q1_districts": query(SQL_DISTRICTS),
        "q2_hosts": query(SQL_HOSTS),
        "q3_top_neighbourhoods": query(SQL_TOP_NEIGHBOURHOODS, ("Entire home/apt", 20)),
        "q4_months": query(SQL_MONTHS),
        "q5_revenue_share": query(SQL_REVENUE_SHARE),
        "q6_no_reviews": query(SQL_NO_REVIEWS),
    }
    for name, df in results.items():
        print(f"\n--- {name} ---")
        print(df.to_string(index=False))
        df.to_csv(os.path.join(RESULTS_DIR, f"{name}.csv"), index=False)


if __name__ == "__main__":
    main()
