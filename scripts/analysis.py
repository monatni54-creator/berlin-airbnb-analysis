"""
analysis.py   (STEP 4)
Descriptive statistics and tests of the 4 hypotheses.
The regression uses matrix operations in NumPy.
"""

import os

import numpy as np
import pandas as pd

from run_queries import RESULTS_DIR, query

# One table for the whole analysis: listings + host + district
SQL_ALL = """
    SELECT l.*, h.is_superhost, h.host_type, h.years_as_host, n.neighbourhood, n.district
    FROM listings l
    JOIN hosts h          ON l.host_id = h.host_id
    JOIN neighbourhoods n ON l.neighbourhood_id = n.neighbourhood_id
"""


def describe_columns(df, columns):
    """Mean, median, standard deviation, quartiles and skewness for the chosen columns."""
    table = df[columns].describe().T
    table["skewness"] = df[columns].skew()   # above 1 = long tail on the right
    return table.round(2)


def linear_regression(X, y):
    """
    Linear regression with the matrix formula: beta = (X'X)^-1 X'y

    Parameters:
    -----------
    X : matrix, one row = one listing, one column = one variable
    y : vector, the variable we want to explain

    Returns:
    --------
    beta (first value = intercept), R squared
    """
    X = np.c_[np.ones(len(X)), X]              # add a column of 1s for the intercept
    beta = np.linalg.solve(X.T @ X, X.T @ y)   # same as the formula, but more stable than inv()
    y_predicted = X @ beta
    r_squared = 1 - np.sum((y - y_predicted) ** 2) / np.sum((y - y.mean()) ** 2)
    return beta, r_squared


def bootstrap_difference(group_a, group_b, n_repeats=2000):
    """
    Difference of two means (a - b) with a 95% confidence interval.
    We draw random samples with replacement many times and look at the middle 95% of results.
    If the interval does not contain 0, the difference is not just luck.
    """
    np.random.seed(42)   # same random numbers in every run
    a, b = group_a.to_numpy(), group_b.to_numpy()
    differences = []
    for _ in range(n_repeats):
        sample_a = np.random.choice(a, size=len(a), replace=True)
        sample_b = np.random.choice(b, size=len(b), replace=True)
        differences.append(sample_a.mean() - sample_b.mean())
    low, high = np.percentile(differences, [2.5, 97.5])
    return a.mean() - b.mean(), low, high


def run_regression(df, y, name):
    """
    Explain log(y) with features of the listing and the host.
    With log(y) we can read the result in percent: (exp(beta) - 1) * 100.
    """
    X = pd.DataFrame({
        "distance_km": df["distance_km"],
        "accommodates": df["accommodates"],
        "bathrooms": df["bathrooms"],
        "n_amenities": df["n_amenities"],
        "entire_home": np.where(df["room_type"] == "Entire home/apt", 1, 0),
        "superhost": df["is_superhost"],
        "small_host": np.where(df["host_type"] == "Small (2-5)", 1, 0),
        "professional_host": np.where(df["host_type"] == "Professional (6+)", 1, 0),
    })
    beta, r_squared = linear_regression(X.to_numpy(dtype=float), np.log(y.to_numpy()))
    table = pd.DataFrame({
        "variable": X.columns,
        "effect_percent": ((np.exp(beta[1:]) - 1) * 100).round(1),   # skip the intercept
    })
    print(f"\n--- Regression: log({name}), n = {len(df)}, R2 = {r_squared:.2f} ---")
    print(table.to_string(index=False))
    return table


def print_difference(label, group_a, group_b):
    """Print the result of the bootstrap in one line."""
    diff, low, high = bootstrap_difference(group_a, group_b)
    print(f"{label}: {diff:,.0f} EUR (95% interval: {low:,.0f} to {high:,.0f})")


def main():
    os.makedirs(RESULTS_DIR, exist_ok=True)
    df = query(SQL_ALL)
    active = df[df["is_active"] == 1]   # revenue makes sense only for active listings

    # --- 1) Descriptive statistics ---
    stats = describe_columns(df, ["price", "price_per_guest", "accommodates", "distance_km",
                                  "n_amenities", "rating", "nights_booked", "revenue"])
    print("--- Descriptive statistics ---")
    print(stats.to_string())
    stats.to_csv(os.path.join(RESULTS_DIR, "descriptive_statistics.csv"))

    # --- 2) H1: location and price ---
    # Spearman uses ranks, so extreme prices do not matter much
    rank = df[["price", "distance_km"]].rank()
    corr = np.corrcoef(rank["price"], rank["distance_km"])[0, 1]
    print(f"\nH1: Spearman correlation price / distance = {corr:.2f}")
    price_effects = run_regression(df, df["price"], "price")
    price_effects.to_csv(os.path.join(RESULTS_DIR, "regression_price.csv"), index=False)

    # --- 3) H2 and H3: who earns more? ---
    print()
    print_difference(
        "H2: superhost - other host",
        active.loc[active["is_superhost"] == 1, "revenue"],
        active.loc[active["is_superhost"] == 0, "revenue"],
    )
    print_difference(
        "H3: professional - single host",
        active.loc[active["host_type"] == "Professional (6+)", "revenue"],
        active.loc[active["host_type"] == "Single (1)", "revenue"],
    )
    # The simple difference can be misleading: professional hosts may have bigger flats.
    # The regression compares listings that are SIMILAR in size, location and type.
    revenue_effects = run_regression(active, active["revenue"], "revenue")
    revenue_effects.to_csv(os.path.join(RESULTS_DIR, "regression_revenue.csv"), index=False)

    # --- 4) H4: seasonality ---
    months = query("SELECT month, SUM(n_reviews) AS n_reviews FROM monthly_reviews GROUP BY month")
    month_number = months["month"].str[-2:]   # "2026-08" -> "08"
    summer = months.loc[month_number.isin(["06", "07", "08"]), "n_reviews"].mean()
    winter = months.loc[month_number.isin(["12", "01", "02"]), "n_reviews"].mean()
    print(f"\nH4: reviews per month: summer {summer:,.0f}, winter {winter:,.0f}, "
          f"ratio {summer / winter:.2f}")


if __name__ == "__main__":
    main()
