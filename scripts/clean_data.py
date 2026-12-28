"""
clean_data.py   (STEP 1)
Load the raw Inside Airbnb files, clean them and save 4 clean tables:
neighbourhoods, hosts, listings, monthly_reviews.
"""

import os

import numpy as np
import pandas as pd

from helpers import (
    CLEAN_DIR,
    RAW_DIR,
    SHORT_TERM_MAX_NIGHTS,
    classify_host,
    count_amenities,
    distance_to_centre,
    estimate_nights_booked,
)

# The raw file has 90 columns. We read only the ones we need (faster, less memory).
USE_COLUMNS = [
    "id", "host_id", "host_is_superhost", "hosts_time_as_host_years",
    "calculated_host_listings_count", "neighbourhood_cleansed",
    "latitude", "longitude", "room_type", "accommodates", "bathrooms_text",
    "bedrooms", "beds", "amenities", "price", "minimum_nights",
    "availability_365", "number_of_reviews_ltm", "review_scores_rating",
    "estimated_occupancy_l365d",
]


class DataCleaner:
    """Clean the listings table step by step. Every method returns self, so we can chain them."""

    def __init__(self, df):
        self.df = df.copy()   # never change the original data

    def _report(self, step, n_before):
        """Print how many rows a step removed."""
        n_after = len(self.df)
        print(f"{step:<42} removed {n_before - n_after:>5} rows -> {n_after} left")

    def rename_columns(self):
        """Give the columns shorter and clearer names."""
        self.df = self.df.rename(columns={
            "id": "listing_id",
            "neighbourhood_cleansed": "neighbourhood",
            "hosts_time_as_host_years": "years_as_host",
            "calculated_host_listings_count": "n_listings",
            "number_of_reviews_ltm": "reviews_last_year",
            "review_scores_rating": "rating",
        })
        return self

    def remove_duplicates(self):
        """One listing = one row."""
        n_before = len(self.df)
        self.df = self.df.drop_duplicates(subset="listing_id")
        self._report("Duplicates", n_before)
        return self

    def keep_short_term(self):
        """Keep only short-term rentals (minimum stay below 90 nights)."""
        n_before = len(self.df)
        # 143 listings have no minimum stay. Almost all of them have a price quote
        # for exactly 1 night, so 1 is the right value (the median would be wrong here).
        self.df["minimum_nights"] = self.df["minimum_nights"].fillna(1)
        self.df = self.df[self.df["minimum_nights"] <= SHORT_TERM_MAX_NIGHTS].copy()
        self._report("Medium/long-term rentals (90+ nights)", n_before)
        return self

    def clean_price(self, upper_percentile=99.5):
        """Change price from text to number, remove missing prices and extreme values."""
        # "$1,250.00" -> 1250.0   (the sign is $, but the price quotes are in EUR)
        self.df["price"] = (
            self.df["price"]
            .str.replace("$", "", regex=False)
            .str.replace(",", "", regex=False)
            .astype(float)
        )

        # Price is what we want to explain, so we do NOT fill it with the median:
        # we would invent the answer. We remove these rows instead.
        n_before = len(self.df)
        self.df = self.df.dropna(subset=["price"])
        self._report("Missing price", n_before)

        # Extreme prices are often event spaces or mistakes (e.g. 10 025 EUR per night)
        n_before = len(self.df)
        limit = np.percentile(self.df["price"], upper_percentile)
        self.df = self.df[self.df["price"] <= limit].copy()
        self._report(f"Price above {limit:.0f} EUR (top 0.5%)", n_before)
        return self

    def fill_missing_rooms(self):
        """Fill missing beds and bedrooms with the median of listings for the same number of guests."""
        for col in ["bedrooms", "beds"]:
            n_missing = self.df[col].isna().sum()
            group_median = self.df.groupby("accommodates")[col].transform("median")
            self.df[col] = self.df[col].fillna(group_median)
            print(f"Filled {n_missing} missing values in '{col}'")
        return self

    def add_new_columns(self):
        """Create new variables for the analysis."""
        df = self.df

        # "1.5 shared baths" -> 1.5 ; "Half-bath" has no number -> 0.5
        bath_number = df["bathrooms_text"].str.extract(r"(\d+\.?\d*)")[0].astype(float)
        is_half = df["bathrooms_text"].str.contains("half", case=False, na=False)
        df["bathrooms"] = np.where(is_half, 0.5, bath_number)
        df["bathrooms"] = df["bathrooms"].fillna(df["bathrooms"].median())

        df["n_amenities"] = df["amenities"].apply(count_amenities)
        df["price_per_guest"] = (df["price"] / df["accommodates"]).round(2)
        df["distance_km"] = distance_to_centre(df["latitude"], df["longitude"]).round(2)

        # Host revenue = price per night * estimated number of booked nights
        df["nights_booked"] = estimate_nights_booked(df["reviews_last_year"], df["minimum_nights"])
        df["revenue"] = (df["price"] * df["nights_booked"]).round(2)

        # Active = at least one review in the last 12 months (1 = yes, 0 = no)
        df["is_active"] = np.where(df["reviews_last_year"] > 0, 1, 0)
        df["is_superhost"] = np.where(df["host_is_superhost"] == "t", 1, 0)
        df["host_type"] = df["n_listings"].apply(classify_host)

        self.df = df
        return self

    def get_cleaned_data(self):
        """Return the final table."""
        return self.df.reset_index(drop=True)


def check_occupancy_model(df):
    """Compare our own formula with the column calculated by Inside Airbnb."""
    ours = estimate_nights_booked(df["reviews_last_year"], df["minimum_nights"])
    share_equal = (ours == df["estimated_occupancy_l365d"]).mean() * 100
    print(f"Our occupancy formula agrees with Inside Airbnb for {share_equal:.1f}% of listings")


def clean_neighbourhoods():
    """Load the list of neighbourhoods, fix district names and add an ID."""
    df = pd.read_csv(os.path.join(RAW_DIR, "neighbourhoods.csv"))
    df = df.dropna().rename(columns={"neighbourhood_group": "district"})
    df["district"] = (
        df["district"]
        .str.replace("Wilm.", "Wilmersdorf", regex=False)   # short name -> full name
        .str.replace(" - ", "-", regex=False)
    )
    df = df.sort_values(["district", "neighbourhood"]).reset_index(drop=True)
    df["neighbourhood_id"] = df.index + 1   # 1, 2, 3, ...
    return df[["neighbourhood_id", "neighbourhood", "district"]]


def clean_reviews(listing_ids, first_month="2023-09", last_month="2026-08"):
    """
    Count reviews per listing and month.
    We use 3 full years (36 months). September 2026 is not complete, so we skip it.
    """
    df = pd.read_csv(os.path.join(RAW_DIR, "reviews.csv"))
    df = df[df["listing_id"].isin(listing_ids)].copy()
    df["month"] = df["date"].str[:7]   # "2026-08-15" -> "2026-08"
    df = df[df["month"].between(first_month, last_month)]
    return df.groupby(["listing_id", "month"]).size().reset_index(name="n_reviews")


def main():
    # --- 1) Load data ---
    raw = pd.read_csv(os.path.join(RAW_DIR, "listings.csv.gz"), usecols=USE_COLUMNS)
    print(f"Raw listings: {raw.shape[0]} rows, {raw.shape[1]} columns")
    print("\nMissing values (%):")
    missing = raw.isna().mean() * 100
    print(missing[missing > 0].round(1), "\n")

    # --- 2) Clean listings (method chaining) ---
    data = (
        DataCleaner(raw)
        .rename_columns()
        .remove_duplicates()
        .keep_short_term()
        .clean_price()
        .fill_missing_rooms()
        .add_new_columns()
        .get_cleaned_data()
    )
    check_occupancy_model(data)

    # --- 3) Split into tables: every fact is stored only ONCE ---
    neighbourhoods = clean_neighbourhoods()
    data = data.merge(neighbourhoods, on="neighbourhood", how="left")

    hosts = data[["host_id", "is_superhost", "years_as_host", "n_listings", "host_type"]]
    hosts = hosts.drop_duplicates(subset="host_id")

    listings = data[[
        "listing_id", "host_id", "neighbourhood_id", "room_type", "accommodates",
        "bedrooms", "beds", "bathrooms", "n_amenities", "price", "price_per_guest",
        "minimum_nights", "availability_365", "reviews_last_year", "rating",
        "latitude", "longitude", "distance_km", "nights_booked", "revenue", "is_active",
    ]]
    monthly_reviews = clean_reviews(listings["listing_id"])

    # --- 4) Save clean tables ---
    os.makedirs(CLEAN_DIR, exist_ok=True)
    tables = {
        "neighbourhoods": neighbourhoods,
        "hosts": hosts,
        "listings": listings,
        "monthly_reviews": monthly_reviews,
    }
    print()
    for name, table in tables.items():
        table.to_csv(os.path.join(CLEAN_DIR, f"{name}.csv"), index=False)
        print(f"Saved {name}.csv: {table.shape[0]} rows, {table.shape[1]} columns")


if __name__ == "__main__":
    main()
