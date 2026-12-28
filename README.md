# Berlin Airbnb: Pricing and Host Revenue

Individual project, Python and SQL, University of Warsaw.

## 1. Goal

Find out what drives the price of short-term rentals in Berlin,
and which hosts earn the most from them.

## 2. Research questions and hypotheses

| | Research question | Hypothesis |
|---|---|---|
| 1 | Does location matter for the price? | H1: the closer to the centre, the higher the price per night |
| 2 | Do superhosts earn more? | H2: superhosts have higher estimated revenue than other hosts |
| 3 | Do professional hosts (6+ listings) earn more per listing? | H3: they have higher revenue per listing than hosts with 1 listing |
| 4 | Is demand seasonal? | H4: demand is higher in summer than in winter |

## 3. Data

Source: [Inside Airbnb](https://insideairbnb.com/get-the-data/), Berlin, 19 September 2026 (CC BY 4.0).
Download these files and put them in the folder `data/raw/`:

- [listings.csv.gz](https://data.insideairbnb.com/germany/be/berlin/2026-09-19/data/listings.csv.gz)
- [reviews.csv](https://data.insideairbnb.com/germany/be/berlin/2026-09-19/visualisations/reviews.csv) (the small file from "visualisations")
- [neighbourhoods.csv](https://data.insideairbnb.com/germany/be/berlin/2026-09-19/visualisations/neighbourhoods.csv)

## 4. How to run

Open the project folder in VS Code (File -> Open Folder), open the terminal and run
(on a Mac use `python3` instead of `python`):

```
python -m pip install -r requirements.txt
python main.py
python -m streamlit run app.py
```

`main.py` runs all steps in the right order. You can also run them one by one:
`clean_data.py` -> `create_database.py` -> `run_queries.py` -> `analysis.py` -> `plots.py`
(for example `python scripts/clean_data.py`).

**Public app:** https://berlin-airbnb-analysis.streamlit.app

## 5. Files

| File | What it does |
|---|---|
| `main.py` | runs steps 1-5 |
| `app.py` | Streamlit dashboard with filters, charts and a revenue calculator |
| `scripts/helpers.py` | paths, business rules and small functions |
| `scripts/clean_data.py` | step 1: class `DataCleaner`, cleans the raw data, saves 4 clean tables |
| `scripts/create_database.py` | step 2: creates `data/berlin_airbnb.db` with 4 connected tables |
| `scripts/run_queries.py` | step 3: 6 SQL queries, saves the answers to `results/` |
| `scripts/analysis.py` | step 4: descriptive statistics, regression, bootstrap |
| `scripts/plots.py` | step 5: 8 plots, saved to `plots/` |

## 6. Important decisions

- **Short-term only.** Listings with a minimum stay of 90+ nights are removed (3 821 of 12 376).
- **Currency.** The raw file shows `$`, but the price quotes are in EUR.
- **Missing prices are removed, not filled** (1 784 listings). Price is what we want to explain.
- **Very high prices** (top 0.5%, above 940 EUR) are removed (34 listings).
- **Final sample:** 6 737 listings, 3 543 hosts.

## 7. Results

| Hypothesis | Answer | Evidence |
|---|---|---|
| H1 location | Supported, but weak | Spearman correlation -0.17. Each extra km from the centre: about -1.7% price for similar listings. Size and room type matter much more. |
| H2 superhosts | Supported | They earn about 11 800 EUR more per year on average (95% interval: 10 400 to 13 000). For similar listings: about +65% revenue. |
| H3 professional hosts | Not clearly supported | They earn about 8 600 EUR more on average, but mostly because their flats are bigger and more central. For similar listings: about -3%, no clear difference. |
| H4 season | Supported | A summer month has 1.8 times more reviews than a winter month. |

**Recommendations for a host**

- Compare your price with listings of the same size, room type and district (tab "Calculator").
- Good service matters: superhost status goes together with much higher revenue, but only a slightly higher price.
- Think about higher prices from May to October, when demand is highest.

These are relations, not proof of a cause. For example, a host needs many bookings to become a superhost.

## 8. Limitations

- Revenue is an **estimate**: price x estimated nights. Airbnb does not publish real bookings.
  We assume that 50% of guests write a review and stay 6.3 nights on average.
- Nights are capped at 255 per year. About 40% of active listings reach this cap,
  so differences between the most popular listings are hidden.
- Price is one quote from September 2026, not an average for the year.
- 320 of the 6 737 listings (about 5%) are marked "previous scrape" in the raw file, so their price may be older.
- Revenue is before Airbnb fees, costs and taxes.
- Listings without a price are different: 84% of them have no free days in the calendar.
  Our results describe listings that can really be booked.
- Reviews exist only for listings that are still online, so growth between years is overestimated.
