"""
main.py
Run the whole project: raw files -> clean tables -> database -> SQL -> statistics -> plots.
After that, start the dashboard with:  streamlit run app.py
"""

import os
import sys

# Our scripts are in the folder "scripts", so we tell Python to look there too
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
sys.path.append(os.path.join(BASE_DIR, "scripts"))

import matplotlib

matplotlib.use("Agg")   # save plots to files, do not open windows

import analysis
import clean_data
import create_database
import plots
import run_queries

STEPS = [
    ("Clean the data", clean_data),
    ("Create the database", create_database),
    ("Run SQL queries", run_queries),
    ("Test the hypotheses", analysis),
    ("Save the plots", plots),
]


def main():
    for i, (title, script) in enumerate(STEPS, start=1):
        print(f"\n========== STEP {i}: {title} ==========")
        script.main()
    print("\nDone! Now run: streamlit run app.py")


if __name__ == "__main__":
    main()
