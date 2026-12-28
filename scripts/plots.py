"""
plots.py   (STEP 5)
8 plots. Every function takes a table and returns a figure,
so the same functions are used here (PNG files) and in the Streamlit app.
"""

import os

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import seaborn as sns

from analysis import SQL_ALL
from helpers import BASE_DIR
from run_queries import RESULTS_DIR, query

PLOTS_DIR = os.path.join(BASE_DIR, "plots")

# Colours: blue + orange can be told apart by colour-blind people
BLUE = "#257de0"
ORANGE = "#f47230"
GREY = "#666666"

HOST_ORDER = ["Single (1)", "Small (2-5)", "Professional (6+)"]
SOURCE = "Source: Inside Airbnb, Berlin, September 2026"

# The same value format is used on many axes
EURO = plt.FuncFormatter(lambda x, _: f"€{x:,.0f}")
EURO_K = plt.FuncFormatter(lambda x, _: f"€{x / 1000:.0f}k")


def style_axis(ax, title, xlabel, ylabel, grid_axis="y"):
    """Give every plot the same look: title, axis labels, light grid, source."""
    ax.set_title(title, fontsize=14, fontweight="bold", loc="left")
    ax.set_xlabel(xlabel, fontsize=12)
    ax.set_ylabel(ylabel, fontsize=12)
    if grid_axis is not None:
        ax.grid(axis=grid_axis, linestyle="--", alpha=0.4)
        ax.set_axisbelow(True)   # grid behind the data
    sns.despine(ax=ax)           # remove the top and right border
    ax.figure.text(0.99, 0.005, SOURCE, ha="right", fontsize=8, color=GREY)
    ax.figure.tight_layout(rect=(0, 0.03, 1, 1))   # leave space for the source


# --- 1) Distribution of prices ---
def plot_price_distribution(df):
    """Histogram of the price per night with the median."""
    fig, ax = plt.subplots(figsize=(8, 5))
    ax.hist(df["price"], bins=40, color=BLUE, edgecolor="white")
    median = df["price"].median()
    ax.axvline(median, color=ORANGE, linewidth=2)
    ax.annotate(f"Median: €{median:.0f}", xy=(median, 0.95), xycoords=("data", "axes fraction"),
                xytext=(8, 0), textcoords="offset points", fontsize=11)
    ax.xaxis.set_major_formatter(EURO)
    style_axis(ax, "Price per night", "Price per night", "Number of listings")
    return fig


# --- 2) Price by room type ---
def plot_price_by_room_type(df):
    """Boxplot: median and quartiles for each room type."""
    order = df.groupby("room_type")["price"].median().sort_values(ascending=False).index
    counts = df["room_type"].value_counts()
    fig, ax = plt.subplots(figsize=(8, 5))
    # showfliers=False hides single extreme points, so the boxes are easy to compare
    sns.boxplot(data=df, x="room_type", y="price", order=order, color=BLUE,
                width=0.5, saturation=1, showfliers=False, ax=ax)
    ax.set_xticks(range(len(order)))
    ax.set_xticklabels([f"{room}\n(n = {counts[room]})" for room in order])
    ax.set_ylim(bottom=0)
    ax.yaxis.set_major_formatter(EURO)
    style_axis(ax, "Price by room type (outliers not shown)", "", "Price per night")
    return fig


# --- 3) Price by district ---
def plot_price_by_district(df):
    """Horizontal bars, sorted. Price per guest, because flats have different sizes."""
    data = df.groupby("district")["price_per_guest"].median().sort_values()
    fig, ax = plt.subplots(figsize=(8, 5.5))
    bars = ax.barh(data.index, data.values, color=BLUE, height=0.65)
    ax.bar_label(bars, labels=[f"€{value:.0f}" for value in data], padding=4, fontsize=10)
    ax.set_xlim(0, data.max() * 1.12)   # space for the labels
    ax.xaxis.set_major_formatter(EURO)
    style_axis(ax, "Median price per guest by district", "Price per guest and night", "", "x")
    return fig


# --- 4) H1: distance and price ---
def plot_distance_price(df):
    """Scatter plot + median price in each distance group."""
    edges = [0, 1, 2, 3, 4, 5, 6, 8, 10, 15, 30]
    groups = pd.cut(df["distance_km"], bins=edges)
    medians = (
        df.groupby(groups, observed=True)
        .agg(distance=("distance_km", "median"), price=("price", "median"), n=("price", "size"))
        .query("n >= 10")   # a median of a few listings is not reliable
    )
    fig, ax = plt.subplots(figsize=(8, 5))
    ax.scatter(df["distance_km"], df["price"], s=10, alpha=0.15, color=BLUE, label="One listing")
    ax.plot(medians["distance"], medians["price"], color=ORANGE, linewidth=2.5, marker="o",
            label="Median price in the distance group")
    ax.set_ylim(0, 600)   # a few higher prices are outside the plot
    ax.yaxis.set_major_formatter(EURO)
    legend = ax.legend(frameon=False)
    legend.legend_handles[0].set_alpha(1)   # make the light dot visible in the legend
    style_axis(ax, "Distance to the centre and price (axis cut at €600)",
               "Distance to the Brandenburg Gate (km)", "Price per night")
    return fig


# --- 5) H2 and H3: who earns more? ---
def plot_host_revenue(df):
    """Grouped bars: mean revenue by type of host and superhost status (active listings)."""
    data = df[df["is_active"] == 1].copy()
    data["status"] = np.where(data["is_superhost"] == 1, "Superhost", "Other host")
    order = [host for host in HOST_ORDER if host in data["host_type"].unique()]
    fig, ax = plt.subplots(figsize=(8, 5))
    sns.barplot(data=data, x="host_type", y="revenue", hue="status", order=order,
                hue_order=["Superhost", "Other host"], palette=[BLUE, ORANGE],
                estimator="mean", errorbar=None, width=0.7, gap=0.05, saturation=1, ax=ax)
    for container in ax.containers:
        ax.bar_label(container, fmt=lambda value: f"€{value / 1000:.1f}k", padding=3, fontsize=10)
    ax.yaxis.set_major_formatter(EURO_K)
    ax.margins(y=0.15)
    ax.legend(title="", frameon=False, ncol=2, loc="upper left")
    style_axis(ax, "Mean yearly revenue per listing (estimate)",
               "Type of host (number of listings)", "Revenue per year")
    return fig


# --- 6) H4: demand over time ---
def plot_monthly_reviews(monthly):
    """Line plot of reviews per month. Summer months (June - August) are marked."""
    data = monthly.groupby("month", as_index=False)["n_reviews"].sum()
    data["date"] = pd.to_datetime(data["month"] + "-01")
    fig, ax = plt.subplots(figsize=(9, 5))
    ax.plot(data["date"], data["n_reviews"], color=BLUE, linewidth=2, marker="o", markersize=5)
    for year in data["date"].dt.year.unique():
        start, end = pd.Timestamp(year, 5, 16), pd.Timestamp(year, 8, 16)
        if start > data["date"].min():   # skip summers before our data
            ax.axvspan(start, end, color=ORANGE, alpha=0.12, linewidth=0,
                       label="June - August" if year == data["date"].dt.year.max() else None)
    ax.set_ylim(bottom=0)
    ax.yaxis.set_major_formatter(plt.FuncFormatter(lambda x, _: f"{x:,.0f}"))
    ax.legend(frameon=False, loc="upper left")
    style_axis(ax, "Number of reviews per month (sign of demand)", "", "Reviews")
    return fig


# --- 7) Regression results ---
def plot_regression_effects(price_effects, revenue_effects):
    """Two panels: effect of each variable on price and on revenue (other variables equal)."""
    labels = {
        "distance_km": "1 km further from centre", "accommodates": "1 more guest",
        "bathrooms": "1 more bathroom", "n_amenities": "1 more amenity",
        "entire_home": "Entire home (vs other)", "superhost": "Superhost (vs other)",
        "small_host": "Small host (vs single)", "professional_host": "Professional (vs single)",
    }
    fig, axes = plt.subplots(1, 2, figsize=(11, 5), sharey=True, sharex=True)
    panels = [(price_effects, "Effect on price"), (revenue_effects, "Effect on revenue")]
    for ax, (table, title) in zip(axes, panels):
        names = table["variable"].map(labels)
        bars = ax.barh(names, table["effect_percent"], color=BLUE, height=0.6)
        ax.bar_label(bars, fmt="%+.1f%%", padding=4, fontsize=10)
        ax.axvline(0, color=GREY, linewidth=1)
        ax.set_xlim(-20, 90)
        style_axis(ax, title, "Change in %, other variables equal", "", "x")
    axes[0].invert_yaxis()   # first variable at the top (shared by both panels)
    return fig


# --- 8) Correlations ---
def plot_correlation_heatmap(df):
    """Heatmap of Spearman correlations between numeric variables."""
    columns = ["price", "price_per_guest", "accommodates", "distance_km",
               "n_amenities", "rating", "nights_booked", "revenue"]
    corr = df[columns].corr(method="spearman")
    mask = np.triu(np.ones_like(corr, dtype=bool))   # hide the upper half (it is a mirror)
    colours = sns.blend_palette([ORANGE, "#efefef", BLUE], as_cmap=True)   # grey = no relation
    fig, ax = plt.subplots(figsize=(8, 6.5))
    sns.heatmap(corr.iloc[1:, :-1], mask=mask[1:, :-1], annot=True, fmt=".2f", cmap=colours,
                vmin=-1, vmax=1, linewidths=2, linecolor="white",
                cbar_kws={"label": "Spearman correlation"}, ax=ax)
    ax.tick_params(axis="x", rotation=40)
    plt.setp(ax.get_xticklabels(), ha="right")
    style_axis(ax, "Correlation between variables", "", "", None)
    return fig


def save_plot(fig, name):
    """Save the figure as PNG and close it (frees memory)."""
    save_path = os.path.join(PLOTS_DIR, f"{name}.png")
    fig.savefig(save_path, dpi=300, bbox_inches="tight")
    plt.close(fig)
    print(f"Plot saved as: {save_path}")


def main():
    # --- Load data ---
    df = query(SQL_ALL)
    monthly = query("SELECT * FROM monthly_reviews")
    price_effects = pd.read_csv(os.path.join(RESULTS_DIR, "regression_price.csv"))
    revenue_effects = pd.read_csv(os.path.join(RESULTS_DIR, "regression_revenue.csv"))

    # --- Create and save all plots ---
    os.makedirs(PLOTS_DIR, exist_ok=True)
    save_plot(plot_price_distribution(df), "1_price_distribution")
    save_plot(plot_price_by_room_type(df), "2_price_by_room_type")
    save_plot(plot_price_by_district(df), "3_price_by_district")
    save_plot(plot_distance_price(df), "4_distance_price")
    save_plot(plot_host_revenue(df), "5_host_revenue")
    save_plot(plot_monthly_reviews(monthly), "6_monthly_reviews")
    save_plot(plot_regression_effects(price_effects, revenue_effects), "7_regression_effects")
    save_plot(plot_correlation_heatmap(df), "8_correlation_heatmap")


if __name__ == "__main__":
    main()
