"""
app.py
Streamlit dashboard: Berlin Airbnb prices and host revenue.
Run in the terminal:  streamlit run app.py
"""

import os
import sys

import matplotlib.pyplot as plt
import streamlit as st

# Our functions are in the folder "scripts", so we tell Python to look there too
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
sys.path.append(os.path.join(BASE_DIR, "scripts"))

from analysis import SQL_ALL
from helpers import DB_PATH, MAX_NIGHTS_BOOKED
from plots import (
    plot_correlation_heatmap,
    plot_distance_price,
    plot_host_revenue,
    plot_monthly_reviews,
    plot_price_by_district,
    plot_price_by_room_type,
    plot_price_distribution,
)
from run_queries import query

MIN_LISTINGS = 10   # below this number a median is not reliable

st.set_page_config(page_title="Berlin Airbnb", layout="wide")


# -------------------------------------------------
# DATA
# -------------------------------------------------
# Streamlit runs the whole script again after every click.
# cache_data remembers the result, so we read the database only once.
@st.cache_data
def load_data():
    """Read listings (with host and district) and monthly reviews from SQLite."""
    return query(SQL_ALL), query("SELECT * FROM monthly_reviews")


def show_plot(fig):
    """Show a figure and close it (frees memory)."""
    st.pyplot(fig)
    plt.close(fig)


# -------------------------------------------------
# SIDEBAR FILTERS
# -------------------------------------------------
def filter_data(df):
    """Show the filters in the sidebar and return only the selected listings."""
    st.sidebar.header("Filters")
    districts = st.sidebar.multiselect("District (empty = all)", sorted(df["district"].unique()))
    rooms = st.sidebar.multiselect("Room type (empty = all)", sorted(df["room_type"].unique()))
    guests = st.sidebar.slider("Number of guests", 1, 16, (1, 16))
    max_price = int(df["price"].max()) + 1
    prices = st.sidebar.slider("Price per night (EUR)", 0, max_price, (0, max_price), step=10)
    only_superhosts = st.sidebar.checkbox("Only superhosts")

    selected = df[df["accommodates"].between(*guests) & df["price"].between(*prices)]
    if districts:   # an empty list counts as False = no filter
        selected = selected[selected["district"].isin(districts)]
    if rooms:
        selected = selected[selected["room_type"].isin(rooms)]
    if only_superhosts:
        selected = selected[selected["is_superhost"] == 1]
    return selected


# -------------------------------------------------
# TABS (one function = one tab)
# -------------------------------------------------
def panel_overview(df):
    """Main numbers, map and price distribution."""
    active = df[df["is_active"] == 1]
    col1, col2, col3, col4 = st.columns(4)
    col1.metric("Listings", f"{len(df):,}")
    col2.metric("Median price per night", f"€{df['price'].median():.0f}")
    if active.empty:
        col3.metric("Median revenue per year", "no data")
    else:
        col3.metric("Median revenue per year", f"€{active['revenue'].median():,.0f}",
                    help="Estimate, only listings with a review in the last 12 months")
    col4.metric("Superhost listings", f"{df['is_superhost'].mean() * 100:.0f}%")

    left, right = st.columns(2)
    with left:
        st.subheader("Where are the listings?")
        st.map(df[["latitude", "longitude"]], size=20)
    with right:
        st.subheader("How are prices distributed?")
        show_plot(plot_price_distribution(df))
        st.caption("Most listings are quite cheap, a few are very expensive (long tail on the "
                   "right). That is why we use the median, not the mean.")


def panel_prices(df):
    """What drives the price? (H1)"""
    left, right = st.columns(2)
    with left:
        show_plot(plot_distance_price(df))
        st.caption("H1: the closer to the centre, the higher the price. In the full data the "
                   "relation exists, but it is weak: Spearman correlation -0.17.")
        show_plot(plot_price_by_room_type(df))
    with right:
        show_plot(plot_price_by_district(df))
        st.caption("Price per guest, so that small and big flats can be compared.")
        show_plot(plot_correlation_heatmap(df))
        st.caption("Blue = both go up together, orange = one goes up, the other goes down.")


def panel_revenue(df):
    """Who earns more? (H2 and H3)"""
    active = df[df["is_active"] == 1]
    if len(active) < MIN_LISTINGS:
        st.warning("Too few active listings. Please change the filters.")
        return   # stop here, nothing to draw

    left, right = st.columns(2)
    with left:
        show_plot(plot_host_revenue(df))
    with right:
        st.subheader("What do we see in the full data?")
        st.markdown(
            "- **H2 supported:** superhosts have higher revenue in every group. But this is not "
            "proof of a cause: a host needs many bookings to become a superhost.\n"
            "- **H3 not clearly supported:** professional hosts earn more per listing on average, "
            "but mostly because their flats are bigger and more central. When we compare "
            "similar listings, there is no clear difference (about -3%)."
        )
    st.subheader("Selected listings by district")
    table = (
        active.groupby("district")
        .agg(listings=("listing_id", "count"),
             median_price=("price", "median"),
             median_nights=("nights_booked", "median"),
             median_revenue=("revenue", "median"))
        .sort_values("median_revenue", ascending=False)
        .round(0)
    )
    st.dataframe(table)


def panel_demand(df, monthly):
    """When do guests come? (H4)"""
    selected = monthly[monthly["listing_id"].isin(df["listing_id"])]
    if selected.empty:
        st.warning("No reviews for these filters.")
        return
    show_plot(plot_monthly_reviews(selected))
    st.caption("H4 supported: in the full data, a summer month has 1.8 times more reviews than a "
               "winter month. Growth between years is overestimated, because listings "
               "that were deleted from Airbnb are not in the data.")


def panel_calculator(df):
    """Help a new host: price and revenue of similar listings."""
    st.write("You want to rent out a flat or a room? See what similar listings charge and earn. "
             "This tab uses all data, not the filters from the sidebar.")
    col1, col2, col3 = st.columns(3)
    district = col1.selectbox("District", sorted(df["district"].unique()))
    room = col2.selectbox("Room type", sorted(df["room_type"].unique()))
    guests = col3.number_input("Number of guests", min_value=1, max_value=16, value=2)

    similar = df[
        (df["district"] == district)
        & (df["room_type"] == room)
        & (df["accommodates"] == guests)
        & (df["is_active"] == 1)
    ]
    if len(similar) < MIN_LISTINGS:
        st.info(f"Only {len(similar)} similar listings. We need at least {MIN_LISTINGS} "
                "for a reliable answer. Please try other options.")
        return

    low, median, high = similar["price"].quantile([0.25, 0.5, 0.75])
    col1, col2, col3 = st.columns(3)
    col1.metric("Similar listings", len(similar))
    col2.metric("Median price", f"€{median:.0f}", help="Half of the listings are cheaper")
    col3.metric("Typical price range", f"€{low:.0f} - €{high:.0f}", help="Middle 50% of listings")

    # --- What if? The user chooses the price and the number of nights ---
    price = st.slider("Your price per night (EUR)", 10, 500, min(int(median), 500))
    nights = st.slider("Nights booked per year", 0, 365, int(similar["nights_booked"].median()))
    st.metric("Your revenue per year (before fees, costs and taxes)", f"€{price * nights:,.0f}")

    if price > high:
        st.warning("Your price is higher than 75% of similar listings.")
    elif price < low:
        st.info("Your price is lower than 75% of similar listings.")
    else:
        st.success("Your price is in the typical range.")


def panel_about():
    """Data source, method and limitations."""
    st.markdown(f"""
**Data:** [Inside Airbnb](https://insideairbnb.com/get-the-data/), Berlin, 19 September 2026 (CC BY 4.0).

**How do we estimate revenue?** Airbnb does not publish bookings, so we use reviews:

1. bookings = reviews in the last 12 months / 0.5 (we assume that 50% of guests write a review)
2. nights = bookings x 6.3 nights (or the minimum stay, if it is longer), at most {MAX_NIGHTS_BOOKED} per year
3. revenue = price per night x nights

**Limitations**

- Revenue is an estimate, before fees, costs and taxes.
- About 40% of active listings reach the maximum of {MAX_NIGHTS_BOOKED} nights.
- Price is one quote from September 2026, not an average for the year.
- Only short-term rentals (minimum stay below 90 nights) with a known price.
""")


# -------------------------------------------------
# MAIN
# -------------------------------------------------
def main():
    st.title("Berlin Airbnb: prices and host revenue")
    st.caption("What drives the price of short-term rentals, and which hosts earn the most?")

    if not os.path.exists(DB_PATH):
        st.error("Database not found. Please run first: python main.py")
        st.stop()

    df, monthly = load_data()
    selected = filter_data(df)

    tabs = st.tabs(["Overview", "Prices", "Host revenue", "Demand", "Calculator", "About the data"])
    if len(selected) < MIN_LISTINGS:
        for tab in tabs[:4]:
            tab.warning(f"Only {len(selected)} listings match the filters. Please change them.")
    else:
        with tabs[0]:
            panel_overview(selected)
        with tabs[1]:
            panel_prices(selected)
        with tabs[2]:
            panel_revenue(selected)
        with tabs[3]:
            panel_demand(selected, monthly)
    with tabs[4]:
        panel_calculator(df)
    with tabs[5]:
        panel_about()


if __name__ == "__main__":
    main()
