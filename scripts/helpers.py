"""
helpers.py
Paths, constants and small functions used by the other scripts.
Each function does ONE job, so it is easy to test and to explain.
"""

import os

import numpy as np

# --- 1) Paths ---
# We build paths from the location of THIS file, not from the working directory.
# This way the project works on every computer (Windows and Mac).
BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RAW_DIR = os.path.join(BASE_DIR, "data", "raw")
CLEAN_DIR = os.path.join(BASE_DIR, "data", "clean")
DB_PATH = os.path.join(BASE_DIR, "data", "berlin_airbnb.db")

# --- 2) Business rules (all in ONE place, easy to change) ---
SHORT_TERM_MAX_NIGHTS = 89   # minimum stay of 90+ nights = medium/long-term rental, not our topic
REVIEW_RATE = 0.5            # assumption: 50% of guests write a review
AVG_STAY_NIGHTS = 6.3        # assumption: average length of stay in Berlin
MAX_NIGHTS_BOOKED = 255      # cap: 70% of 365 nights, so that we do not overestimate

# City centre = Brandenburg Gate
CENTRE_LAT = 52.5163
CENTRE_LON = 13.3777


def distance_to_centre(lat, lon):
    """
    Distance in km from each listing to the Brandenburg Gate (haversine formula).

    Parameters:
    -----------
    lat, lon : numbers or whole columns, in degrees

    Returns:
    --------
    distance in km
    """
    earth_radius = 6371   # km
    lat1, lon1 = np.radians(lat), np.radians(lon)   # degrees -> radians
    lat2, lon2 = np.radians(CENTRE_LAT), np.radians(CENTRE_LON)

    a = (
        np.sin((lat2 - lat1) / 2) ** 2
        + np.cos(lat1) * np.cos(lat2) * np.sin((lon2 - lon1) / 2) ** 2
    )
    return 2 * earth_radius * np.arcsin(np.sqrt(a))


def estimate_nights_booked(reviews_last_year, minimum_nights):
    """
    Estimate how many nights were booked in the last 12 months.
    Airbnb does not publish bookings, so we start from the number of reviews
    (the method of Inside Airbnb):

        bookings = reviews / review rate          (not every guest writes a review)
        nights   = bookings * length of stay      (at least the minimum stay)
        nights   = never more than 255            (70% of the year)
    """
    bookings = reviews_last_year / REVIEW_RATE
    length_of_stay = np.maximum(minimum_nights, AVG_STAY_NIGHTS)
    nights = bookings * length_of_stay
    return np.minimum(nights, MAX_NIGHTS_BOOKED).round()


def classify_host(n_listings):
    """Return the type of host, based on the number of listings in Berlin."""
    if n_listings == 1:
        return "Single (1)"
    elif n_listings <= 5:
        return "Small (2-5)"
    else:
        return "Professional (6+)"


def count_amenities(text):
    """Count amenities. The text looks like a list: '["Wifi", "Kitchen"]'."""
    if text == "[]":
        return 0
    return text.count('", "') + 1   # 2 items have 1 separator between them
