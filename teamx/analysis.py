import json
import math
from pathlib import Path

import pandas as pd


PROJECT_ROOT = Path(__file__).resolve().parents[1]
OUTPUT_DIR = PROJECT_ROOT / "results" / "outputs"
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)


def run_analysis(historical, county, employment, integrated) -> dict:
    # Turn date text into real date values before doing time based summaries.
    historical["extract"] = pd.to_datetime(
        historical["extract"], utc=True, errors="coerce"
    )
    county["date_time_stamp"] = pd.to_datetime(
        county["date_time_stamp"], errors="coerce"
    )

    measures = ["ncovidconf", "ndischcovidconf", "adcconf"]
    descriptive = (
        historical[measures]
        .agg(["count", "mean", "median", "min", "max"])
        .to_dict()
    )

    # Work out the average value for each month.
    monthly = (
        historical.set_index("extract")
        .resample("ME")[measures]
        .mean()
        .reset_index()
    )
    monthly.to_csv(OUTPUT_DIR / "monthly_historical_summary.csv", index=False)

    # Group the historical data by year and save a small summary table.
    yearly = (
        historical.groupby("year", as_index=False)[measures]
        .agg(["count", "mean", "median", "sum"])
    )
    yearly.columns = [
        "_".join(str(part).strip("_") for part in column if str(part))
        if isinstance(column, tuple)
        else str(column)
        for column in yearly.columns
    ]
    yearly.to_csv(OUTPUT_DIR / "yearly_historical_summary.csv", index=False)

    # Keep only the latest county row that is available for each county.
    county_latest = (
        county.sort_values(["countyname", "date_time_stamp"])
        .groupby("countyname", as_index=False)
        .tail(1)
        .sort_values("confirmed_covid_19_cases_cumulative", ascending=False)
    )
    county_latest.to_csv(OUTPUT_DIR / "county_latest_summary.csv", index=False)

    top_counties = county_latest.head(10)[
        [
            "countyname",
            "confirmed_covid_19_cases_cumulative",
            "cases_per_1000",
        ]
    ]
    top_counties.to_csv(OUTPUT_DIR / "top_10_counties.csv", index=False)

    latest_valid = county_latest.dropna(
        subset=["confirmed_covid_19_cases_cumulative"]
    )
    county_comparison = {
        "highest_county": latest_valid.iloc[0]["countyname"],
        "highest_cumulative_cases": float(
            latest_valid.iloc[0]["confirmed_covid_19_cases_cumulative"]
        ),
        "lowest_county": latest_valid.iloc[-1]["countyname"],
        "lowest_cumulative_cases": float(
            latest_valid.iloc[-1]["confirmed_covid_19_cases_cumulative"]
        ),
    }

    # Compare the average employment rate for men and women.
    male = employment[
        (employment["sex"] == "1") & (employment["education"] == "-") & (employment["age_group"] == "-")
    ]["employment_rate"]
    female = employment[
        (employment["sex"] == "2")
        & (employment["education"] == "-")
        & (employment["age_group"] == "-")
    ]["employment_rate"]
    gender_comparison = pd.DataFrame(
        {
            "sex": ["Male", "Female"],
            "mean_employment_rate": [male.mean(), female.mean()],
            "median_employment_rate": [male.median(), female.median()],
        }
    )
    gender_comparison.to_csv(
        OUTPUT_DIR / "gender_employment_summary.csv", index=False
    )

    individual_age = employment[
        (employment["sex"] == "-")
        & (employment["education"] == "-")
        & (employment["age_group"] != "-")
        & (employment["age_group_label"] != "25 - 54 years")
    ]
    age_summary = (
        individual_age.groupby("age_group_label", as_index=False)[
            "employment_rate"
        ]
        .agg(["count", "mean", "median"])
    )
    aggregate_age = employment[
        (employment["sex"] == "-")
        & (employment["education"] == "-")
        & (employment["age_group_label"] == "25 - 54 years")
    ]
    age_aggregate_summary = (
        aggregate_age.groupby("age_group_label", as_index=False)[
            "employment_rate"
        ]
        .agg(["count", "mean", "median"])
    )
    age_summary.to_csv(OUTPUT_DIR / "age_employment_summary.csv", index=False)

    education_summary = (
        employment[
            (employment["sex"] == "-")
            & (employment["education"] != "-")
            & (employment["age_group"] == "-")
        ]
        .groupby("education_label", as_index=False)["employment_rate"]
        .agg(["count", "mean", "median"])
    )
    education_summary.to_csv(
        OUTPUT_DIR / "education_employment_summary.csv", index=False
    )

    quarterly_employment = (
        employment[
            (employment["sex"] == "-")
            & (employment["education"] == "-")
            & (employment["age_group"] == "-")
        ]
        .groupby("quarter", as_index=False)["employment_rate"]
        .mean()
    )
    quarterly_employment.to_csv(
        OUTPUT_DIR / "quarterly_employment_summary.csv", index=False
    )

    # Put each quarter into a simple stage of the COVID-19 period.
    def period_label(quarter):
        try:
            year = int(str(quarter)[:4])
        except (TypeError, ValueError):
            return "Unknown"
        if year < 2020:
            return "Pre-pandemic"
        if year <= 2021:
            return "Pandemic"
        return "Post-pandemic"

    employment_period = employment[
        (employment["sex"] == "-")
        & (employment["education"] == "-")
        & (employment["age_group"] == "-")
    ].copy()
    employment_period["period"] = employment_period["quarter"].map(
        period_label
    )
    period_summary = (
        employment_period.groupby("period", as_index=False)["employment_rate"]
        .agg(["count", "mean", "median"])
    )
    period_summary.to_csv(
        OUTPUT_DIR / "employment_period_summary.csv", index=False
    )

    correlation = None
    correlation_frame = None
    if {"ncovidconf_mean", "employment_rate_all"}.issubset(integrated.columns):
        correlation_frame = integrated[
            ["ncovidconf_mean", "employment_rate_all"]
        ].dropna()
        if len(correlation_frame) >= 3 and (correlation_frame.nunique() > 1).all():
            correlation = float(
                correlation_frame["ncovidconf_mean"].corr(
                    correlation_frame["employment_rate_all"]
                )
            )

    if correlation is not None and not math.isfinite(correlation):
        correlation = None
    (OUTPUT_DIR / "correlation.json").write_text(
        json.dumps(
            {
                "variables": ["ncovidconf_mean", "employment_rate_all"],
                "pearson_r": correlation,
                "n_quarters": len(correlation_frame) if correlation_frame is not None else 0,
                "interpretation": (
                    "Descriptive association only; not causal."
                ),
            },
            indent=2,
        ),
        encoding="utf-8",
    )

    results = {
        "descriptive_historical": descriptive,
        "county_comparison": county_comparison,
        "top_10_counties": top_counties.to_dict("records"),
        "gender_comparison": gender_comparison.to_dict("records"),
        "age_summary": age_summary.to_dict("records"),
        "age_aggregate_summary": age_aggregate_summary.to_dict("records"),
        "education_summary": education_summary.to_dict("records"),
        "employment_period_summary": period_summary.to_dict("records"),
        "quarterly_employment_correlation": correlation,
    }
    def json_safe(value):
        if isinstance(value, dict):
            return {key: json_safe(item) for key, item in value.items()}
        if isinstance(value, list):
            return [json_safe(item) for item in value]
        if isinstance(value, float) and not math.isfinite(value):
            return None
        return value

    (OUTPUT_DIR / "analysis_summary.json").write_text(
        json.dumps(json_safe(results), indent=2, default=str, allow_nan=False),
        encoding="utf-8",
    )
    pd.DataFrame(
        [
            {
                "count": len(integrated),
                "complete_correlation_observations": len(correlation_frame)
                if correlation_frame is not None
                else 0,
                "period_start": integrated["quarter"].iloc[0],
                "period_end": integrated["quarter"].iloc[-1],
                "correlation": correlation,
            }
        ]
    ).to_csv(OUTPUT_DIR / "integrated_analysis_summary.csv", index=False)
    return results
