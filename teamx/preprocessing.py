import itertools
import re

import numpy as np
import pandas as pd


def preprocess_historical(raw: pd.DataFrame) -> tuple[pd.DataFrame, dict]:
    # We work on a copy so that the original loaded CSV stays unchanged.
    frame = raw.copy()
    frame.columns = [str(column).strip().lower() for column in frame.columns]
    duplicate_count = int(frame["objectid"].duplicated().sum())
    frame["extract"] = pd.to_datetime(
        frame["extract"], errors="coerce", utc=True, format="mixed"
    )
    frame = frame.sort_values("extract").drop_duplicates(subset=["objectid"])
    if frame["extract"].isna().any():
        raise ValueError("Historical source contains invalid dates")
    if frame["extract"].duplicated().any():
        raise ValueError("Historical source contains duplicate timestamps")
    # Missing discharge observations remain missing.
    # We do not insert zero because it may mean an unknown value.
    frame["year"] = frame["extract"].dt.year
    frame["month"] = frame["extract"].dt.month
    frame["quarter"] = (
        frame["extract"].dt.tz_localize(None).dt.to_period("Q").astype(str)
    )
    for column in ("ncovidconf", "ndischcovidconf", "adcconf"):
        frame[column] = pd.to_numeric(frame[column], errors="coerce")
    return frame, {
        "missing_ndischcovidconf": int(frame["ndischcovidconf"].isna().sum()),
        "missing_treatment": "preserved as null",
        "duplicate_objectids_removed": duplicate_count,
    }


def preprocess_county(raw: pd.DataFrame) -> tuple[pd.DataFrame, dict]:
    # Make county column names easier to use in Python.
    frame = raw.copy()
    frame.columns = [
        re.sub(r"[^a-z0-9]+", "_", str(column).strip().lower()).strip("_")
        for column in frame.columns
    ]
    duplicate_count = int(frame["objectid"].duplicated().sum())
    frame["date_time_stamp"] = pd.to_datetime(
        frame["date_time_stamp"], errors="coerce", format="mixed"
    )
    frame["countyname"] = (
        frame["countyname"].astype("string").str.strip().str.title()
    )
    frame["populationproportioncovidcases"] = pd.to_numeric(
        frame["populationproportioncovidcases"], errors="coerce"
    )
    frame["confirmed_covid_19_cases_cumulative"] = pd.to_numeric(
        frame["confirmed_covid_19_cases_cumulative"], errors="coerce"
    )
    frame = frame.sort_values(["countyname", "date_time_stamp"])
    frame = frame.drop_duplicates(subset=["objectid"])
    if frame["date_time_stamp"].isna().any() or frame["countyname"].isna().any():
        raise ValueError("County source contains invalid dates or missing names")
    if frame.duplicated(["countyname", "date_time_stamp"]).any():
        raise ValueError("Duplicate county/timestamp observations")
    frame["populationcensus16"] = pd.to_numeric(frame["populationcensus16"], errors="coerce")
    frame["year"] = frame["date_time_stamp"].dt.year
    frame["month"] = frame["date_time_stamp"].dt.month
    frame["quarter"] = frame["date_time_stamp"].dt.to_period("Q").astype(str)
    missing = int(frame["populationproportioncovidcases"].isna().sum())
    # Death and recovered fields are omitted because
    # all their source values are empty.
    keep = [
        "objectid",
        "countyname",
        "populationcensus16",
        "date_time_stamp",
        "confirmed_covid_19_cases_cumulative",
        "populationproportioncovidcases",
        "year",
        "month",
        "quarter",
    ]
    frame = frame[[column for column in keep if column in frame.columns]]
    frame["cases_per_1000"] = (
        frame["confirmed_covid_19_cases_cumulative"]
        / frame["populationcensus16"].where(frame["populationcensus16"] > 0)
        * 1000
    )
    return frame, {
        "missing_population_proportion": missing,
        "missing_treatment": "preserved as null",
        "duplicate_objectids_removed": duplicate_count,
        "excluded_columns": [
            "confirmedcoviddeaths",
            "confirmedcovidrecovered",
            "shape_area",
            "shape_length",
        ],
    }


def preprocess_employment(document: dict) -> tuple[pd.DataFrame, dict]:
    # This JSON file is a small multi-dimensional table.
    # It is unpacked into normal rows that Pandas can use.
    dataset = document["dataset"]
    dimensions = dataset["dimension"]
    dimension_ids = dataset["dimension"]["id"]
    sizes = dataset["dimension"]["size"]
    values = dataset["value"]

    if len(values) != int(np.prod(sizes)):
        raise ValueError(
            "JSON value count "
            f"{len(values)} does not match cube size {np.prod(sizes)}"
        )

    categories = {}
    for dimension_id in dimension_ids:
        category = dimensions[dimension_id]["category"]
        index = category["index"]
        labels = category["label"]
        categories[dimension_id] = [
            (code, labels.get(code, str(code)))
            for code, position in sorted(
                index.items(), key=lambda item: item[1]
            )
        ]

    records = []
    for position, values_tuple in enumerate(
        itertools.product(
            *(categories[dimension_id] for dimension_id in dimension_ids)
        )
    ):
        row = {}
        for dimension_id, (code, label) in zip(dimension_ids, values_tuple):
            row[dimension_id] = code
            row[f"{dimension_id}_label"] = label
        row["employment_rate"] = values[position]
        records.append(row)

    frame = pd.DataFrame(records)
    frame["quarter_code"] = frame["TLIST(Q1)"]
    frame["quarter"] = frame["TLIST(Q1)_label"]
    frame["quarter_date"] = pd.PeriodIndex(
        frame["quarter"], freq="Q"
    ).to_timestamp()
    frame["sex"] = frame["C02199V02655"]
    frame["sex_label"] = frame["C02199V02655_label"]
    frame["education"] = frame["C04283V05060"]
    frame["education_label"] = frame["C04283V05060_label"]
    frame["age_group"] = frame["C02076V02508"]
    frame["age_group_label"] = frame["C02076V02508_label"]
    frame = frame[
        [
            "quarter_code",
            "quarter",
            "quarter_date",
            "sex",
            "sex_label",
            "education",
            "education_label",
            "age_group",
            "age_group_label",
            "employment_rate",
        ]
    ]
    return frame, {
        "record_count": len(frame),
        "expected_record_count": int(np.prod(sizes)),
        "null_employment_rates": int(frame["employment_rate"].isna().sum()),
        "quarter_count": frame["quarter"].nunique(),
    }
