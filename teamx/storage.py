from pathlib import Path

import pandas as pd
from sqlalchemy import text


PROJECT_ROOT = Path(__file__).resolve().parents[1]
OUTPUT_DIR = PROJECT_ROOT / "results" / "outputs"
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)


def save_processed(engine, historical, county, employment) -> dict:
    # Replace old processed tables.
    # This stops a fresh pipeline run from mixing old and new data.
    with engine.begin() as connection:
        historical.to_sql("processed_historical_covid", connection, if_exists="replace", index=False)
        county.to_sql("processed_county_covid", connection, if_exists="replace", index=False)
        employment.to_sql("processed_employment", connection, if_exists="replace", index=False)
    return {
        "historical": len(historical),
        "county": len(county),
        "employment": len(employment),
    }


def build_integrated_quarterly(
    engine, historical, county, employment
) -> pd.DataFrame:
    # Start from the historical file and calculate one row for each quarter.
    covid_historical = (
        historical.assign(
            extract=pd.to_datetime(
                historical["extract"], utc=True, errors="coerce"
            )
        )
        .dropna(subset=["extract"])
        .set_index("extract")
        .resample("QE")
        .agg(
            ncovidconf_mean=("ncovidconf", "mean"),
            ncovidconf_sum=("ncovidconf", lambda values: values.sum(min_count=1)),
            ndischcovidconf_mean=("ndischcovidconf", "mean"),
            adcconf_mean=("adcconf", "mean"),
        )
        .reset_index()
    )
    covid_historical["quarter"] = (
        covid_historical["extract"]
        .dt.tz_localize(None)
        .dt.to_period("Q")
        .astype(str)
    )

    county_quarter = (
        county.assign(
            date_time_stamp=pd.to_datetime(
                county["date_time_stamp"], errors="coerce", format="mixed"
            )
        )
        .dropna(subset=["date_time_stamp"])
        .copy()
    )
    county_quarter["quarter"] = (
        county_quarter["date_time_stamp"].dt.to_period("Q").astype(str)
    )
    # Use one latest snapshot for each county/quarter, not all cumulative daily rows.
    county_quarter = county_quarter.sort_values("date_time_stamp").groupby(
        ["countyname", "quarter"], as_index=False
    ).tail(1)
    county_summary = county_quarter.groupby("quarter", as_index=False).agg(
        county_cases_max=("confirmed_covid_19_cases_cumulative", "max"),
        county_population_adjusted_mean=("cases_per_1000", "mean"),
    )

    summary_employment = (
        employment[
            (employment["sex"] == "-")
            & (employment["education"] == "-")
            & (employment["age_group"] == "-")
        ]
        .copy()
        .sort_values("quarter")
    )
    summary_employment = summary_employment[["quarter", "employment_rate"]]
    summary_employment = summary_employment.rename(
        columns={"employment_rate": "employment_rate_all"}
    )

    integrated = (
        covid_historical[
            [
                "quarter",
                "ncovidconf_mean",
                "ncovidconf_sum",
                "ndischcovidconf_mean",
                "adcconf_mean",
            ]
        ]
        .merge(county_summary, on="quarter", how="outer", validate="one_to_one")
        .merge(summary_employment, on="quarter", how="outer", validate="one_to_one")
        .sort_values("quarter")
    )
    integrated.to_sql(
        "integrated_quarterly", engine, if_exists="replace", index=False
    )
    integrated.to_csv(OUTPUT_DIR / "integrated_quarterly.csv", index=False)
    return integrated


def retrieve_processed(engine) -> dict[str, pd.DataFrame]:
    names = [
        "processed_historical_covid",
        "processed_county_covid",
        "processed_employment",
        "integrated_quarterly",
    ]
    return {
        name: pd.read_sql(f"SELECT * FROM {name}", engine) for name in names
    }
