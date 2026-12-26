import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import seaborn as sns
from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parents[1]
FIGURES_DIR = PROJECT_ROOT / "results" / "figures"
FIGURES_DIR.mkdir(parents=True, exist_ok=True)
sns.set_theme(style="whitegrid")


def _save(title, xlabel, ylabel):
    plt.title(title)
    plt.xlabel(xlabel)
    plt.ylabel(ylabel)
    plt.tight_layout()


def generate_charts(historical, county, employment, integrated) -> list[Path]:
    # Make a copy and convert date text once, before creating all the charts.
    historical = historical.copy()
    historical["extract"] = pd.to_datetime(
        historical["extract"], utc=True, errors="coerce"
    )
    charts = []

    plt.figure(figsize=(12, 6))
    for column, label in [
        ("ncovidconf", "ncovidconf (ICU source)"),
        ("ndischcovidconf", "ndischcovidconf"),
        ("adcconf", "adcconf"),
    ]:
        valid = historical.dropna(subset=["extract", column])
        plt.plot(valid["extract"], valid[column], label=label, linewidth=1.5)
    plt.legend()
    _save("Historical COVID-19 Activity in Ireland", "Date", "Observed value")
    path = FIGURES_DIR / "1_historical_covid_activity.png"
    plt.savefig(path, dpi=160)
    charts.append(path)
    plt.close()

    monthly = (
        historical.set_index("extract")[
            ["ncovidconf", "ndischcovidconf", "adcconf"]
        ]
        .resample("ME")
        .mean()
    )
    monthly.plot(figsize=(12, 6), linewidth=2)
    _save("Monthly COVID-19 Trends", "Month", "Monthly mean")
    plt.legend(["ncovidconf", "ndischcovidconf", "adcconf"])
    path = FIGURES_DIR / "2_monthly_covid_trends.png"
    plt.savefig(path, dpi=160)
    charts.append(path)
    plt.close()

    yearly = historical.groupby("year")[
        ["ncovidconf", "ndischcovidconf", "adcconf"]
    ].mean()
    yearly.plot(kind="bar", figsize=(12, 6))
    _save("Yearly COVID-19 Trends", "Year", "Yearly mean")
    plt.xticks(rotation=0)
    path = FIGURES_DIR / "3_yearly_covid_trends.png"
    plt.savefig(path, dpi=160)
    charts.append(path)
    plt.close()

    county_latest = (
        county.assign(
            date_time_stamp=pd.to_datetime(
                county["date_time_stamp"], errors="coerce"
            )
        )
        .sort_values(["countyname", "date_time_stamp"])
        .groupby("countyname", as_index=False)
        .tail(1)
    )
    top_counties = county_latest.nlargest(10, "confirmed_covid_19_cases_cumulative")
    plt.figure(figsize=(12, 7))
    sns.barplot(
        data=top_counties,
        x="confirmed_covid_19_cases_cumulative",
        y="countyname",
        hue="countyname",
        legend=False,
        palette="Blues_r",
    )
    _save(
        "Top 10 Counties by Latest Cumulative Cases",
        "Latest cumulative cases",
        "County",
    )
    path = FIGURES_DIR / "4_top_10_counties.png"
    plt.savefig(path, dpi=160)
    charts.append(path)
    plt.close()

    plt.figure(figsize=(12, 9))
    sns.barplot(
        data=county_latest.sort_values("cases_per_1000", ascending=False),
        y="countyname",
        x="cases_per_1000",
        hue="countyname",
        legend=False,
    )
    _save(
        "Population-adjusted Cumulative Cases (26 Counties)",
        "Cases per 1,000 (2016 population)",
        "County",
    )
    path = FIGURES_DIR / "5_county_comparison.png"
    plt.savefig(path, dpi=160)
    charts.append(path)
    plt.close()

    top_names = top_counties["countyname"].tolist()
    county_trend = county[county["countyname"].isin(top_names)].copy()
    county_trend["date_time_stamp"] = pd.to_datetime(
        county_trend["date_time_stamp"], errors="coerce"
    )
    plt.figure(figsize=(13, 7))
    sns.lineplot(
        data=county_trend,
        x="date_time_stamp",
        y="confirmed_covid_19_cases_cumulative",
        hue="countyname",
        linewidth=1.2,
    )
    _save(
        "COVID-19 Cumulative Trends in Selected Counties",
        "Date",
        "Cumulative confirmed cases",
    )
    path = FIGURES_DIR / "6_county_trends.png"
    plt.savefig(path, dpi=160)
    charts.append(path)
    plt.close()

    summary_gender = employment[
        (employment["sex"].isin(["1", "2"]))
        & (employment["education"] == "-")
        & (employment["age_group"] == "-")
    ].copy()
    summary_gender["Gender"] = summary_gender["sex"].map(
        {"1": "Male", "2": "Female"}
    )
    plt.figure(figsize=(12, 6))
    sns.lineplot(
        data=summary_gender,
        x="quarter",
        y="employment_rate",
        hue="Gender",
    )
    plt.xticks(rotation=45)
    _save("Male and Female Employment Rates", "Quarter", "Employment rate (%)")
    path = FIGURES_DIR / "7_male_female_employment.png"
    plt.savefig(path, dpi=160)
    charts.append(path)
    plt.close()

    age = (
        employment[
            (employment["sex"] == "-")
            & (employment["education"] == "-")
            & (employment["age_group"] != "-")
            & (employment["age_group_label"] != "25 - 54 years")
        ]
        .groupby("age_group_label")["employment_rate"]
        .mean()
        .sort_values()
    )
    age.plot(kind="barh", figsize=(12, 7))
    _save(
        "Mean Employment Rate by Age Group",
        "Mean employment rate (%)",
        "Age group",
    )
    path = FIGURES_DIR / "8_employment_by_age.png"
    plt.savefig(path, dpi=160)
    charts.append(path)
    plt.close()

    education = employment[
        (employment["sex"] == "-")
        & (employment["education"] != "-")
        & (employment["age_group"] == "-")
    ].dropna(subset=["employment_rate"])
    education = (
        education[
            education.groupby("education_label")["employment_rate"].transform(
                "count"
            )
            > 0
        ]
        .groupby("education_label")["employment_rate"]
        .mean()
        .sort_values()
    )
    education.plot(kind="barh", figsize=(12, 7))
    _save(
        "Mean Employment Rate by Education Level",
        "Mean employment rate (%)",
        "Education level",
    )
    path = FIGURES_DIR / "9_employment_by_education.png"
    plt.savefig(path, dpi=160)
    charts.append(path)
    plt.close()

    quarterly = employment[
        (employment["sex"] == "-")
        & (employment["education"] == "-")
        & (employment["age_group"] == "-")
    ].sort_values("quarter")
    plt.figure(figsize=(12, 6))
    plt.plot(
        quarterly["quarter"],
        quarterly["employment_rate"],
        marker="o",
        linewidth=2,
    )
    plt.xticks(rotation=45)
    _save("Quarterly Employment Rate Trend", "Quarter", "Employment rate (%)")
    path = FIGURES_DIR / "10_quarterly_employment.png"
    plt.savefig(path, dpi=160)
    charts.append(path)
    plt.close()

    if "ncovidconf_mean" in integrated.columns:
        compare = integrated.dropna(
            subset=["ncovidconf_mean", "employment_rate_all"]
        ).copy()
        fig, ax1 = plt.subplots(figsize=(13, 7))
        ax1.plot(
            compare["quarter"],
            compare["ncovidconf_mean"],
            color="#1f77b4",
            marker="o",
            label="Mean historical COVID activity",
        )
        ax1.set_xlabel("Quarter")
        ax1.set_ylabel("Mean COVID activity", color="#1f77b4")
        ax2 = ax1.twinx()
        ax2.plot(
            compare["quarter"],
            compare["employment_rate_all"],
            color="#d62728",
            marker="o",
            label="Employment rate",
        )
        ax2.set_ylabel("Employment rate (%)", color="#d62728")
        ax1.tick_params(axis="x", rotation=45)
        fig.suptitle("COVID-19 Activity and Employment by Quarter")
        fig.tight_layout()
        path = FIGURES_DIR / "11_covid_employment_comparison.png"
        fig.savefig(path, dpi=160)
        charts.append(path)
        plt.close(fig)

    monthly["moving_average"] = (
        monthly["ncovidconf"].rolling(window=3, min_periods=1).mean()
    )
    plt.figure(figsize=(12, 6))
    plt.plot(monthly.index, monthly["ncovidconf"], label="Monthly mean")
    plt.plot(
        monthly.index,
        monthly["moving_average"],
        label="3-month moving average",
        linewidth=2.5,
    )
    plt.legend()
    _save("COVID-19 Time-Series Trend", "Month", "Monthly mean")
    path = FIGURES_DIR / "12_covid_moving_average.png"
    plt.savefig(path, dpi=160)
    charts.append(path)
    plt.close()
    return charts
