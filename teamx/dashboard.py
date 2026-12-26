import os
from pathlib import Path

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st
from dotenv import load_dotenv
from scipy.stats import pearsonr, spearmanr
from sqlalchemy import create_engine, text


PROJECT_ROOT = Path(__file__).resolve().parents[1]
load_dotenv(PROJECT_ROOT / ".env")
DATABASE_URL = os.getenv(
    "POSTGRES_URL",
    "postgresql+psycopg://postgres:postgres@localhost:5432/covid_analytics",
)

NAVY = "#17365D"
SECONDARY_NAVY = "#355C85"
TEAL = "#168C91"
PURPLE = "#7656A6"
CORAL = "#E99A55"
GREEN = "#3B8F72"
CUMULATIVE_CASES_COLUMN = "confirmed_covid_19_cases_cumulative"

st.set_page_config(
    page_title="Ireland During COVID-19",
    page_icon="",
    layout="wide",
)


st.markdown(
    """
    <style>
    .stApp {
        background: #F6F8FC;
        color: #24364B;
        font-family: "Segoe UI", Arial, sans-serif;
    }
    .block-container {
        max-width: 1560px;
        padding-top: 1.8rem;
        padding-bottom: 2.8rem;
    }
    h1, h2, h3 {
        color: #17365D;
        letter-spacing: -0.025em;
        font-family: "Segoe UI", Arial, sans-serif;
    }
    h1 { font-size: 2.1rem; margin-bottom: 1.1rem; }
    h2 { font-size: 1.5rem; margin-top: 1.4rem; }
    h3 { font-size: 1.15rem; }
    section[data-testid="stSidebar"] {
        background: #EDF2F9;
        border-right: 1px solid #DCE5F0;
    }
    section[data-testid="stSidebar"] > div {
        padding-top: 1.25rem;
    }
    div[data-testid="stMetric"] {
        min-height: 108px;
        background: #FFFFFF;
        border: 1px solid #E1E8F1;
        border-top: 3px solid #168C91;
        border-radius: 12px;
        padding: 15px 17px;
        box-shadow: 0 3px 12px rgba(23, 54, 93, 0.05);
        transition: box-shadow 140ms ease, transform 140ms ease;
    }
    div[data-testid="stHorizontalBlock"] > div:nth-child(4n + 1)
        div[data-testid="stMetric"] { border-top-color: #17365D; }
    div[data-testid="stHorizontalBlock"] > div:nth-child(4n + 2)
        div[data-testid="stMetric"] { border-top-color: #168C91; }
    div[data-testid="stHorizontalBlock"] > div:nth-child(4n + 3)
        div[data-testid="stMetric"] { border-top-color: #7656A6; }
    div[data-testid="stHorizontalBlock"] > div:nth-child(4n)
        div[data-testid="stMetric"] { border-top-color: #E99A55; }
    div[data-testid="stMetric"]:hover {
        box-shadow: 0 6px 16px rgba(23, 54, 93, 0.09);
        transform: translateY(-1px);
    }
    div[data-testid="stMetricLabel"] {
        color: #52657A;
        font-size: 0.85rem;
    }
    div[data-testid="stMetricValue"] {
        color: #17365D;
        font-size: 1.55rem;
        font-weight: 650;
    }
    div[data-testid="stPlotlyChart"] {
        background: #FFFFFF;
        border: 1px solid #E3EAF2;
        border-radius: 12px;
        padding: 6px;
        box-shadow: 0 2px 8px rgba(23, 54, 93, 0.035);
        transition: box-shadow 140ms ease;
    }
    div[data-testid="stPlotlyChart"]:hover {
        box-shadow: 0 5px 14px rgba(23, 54, 93, 0.08);
    }
    div[data-testid="stButton"] > button {
        border-radius: 8px;
        border-color: #C8D6E6;
        color: #17365D;
    }
    div[data-testid="stButton"] > button:hover {
        border-color: #168C91;
        color: #168C91;
    }
    div[data-testid="stDownloadButton"] > button {
        border-radius: 8px;
        border-color: #D7E1EC;
        color: #17365D;
        background: #FFFFFF;
    }
    div[data-testid="stDownloadButton"] > button:hover {
        border-color: #7656A6;
        color: #7656A6;
    }
    div[data-testid="stTabs"] button[role="tab"] {
        font-weight: 600;
    }
    section[data-testid="stSidebar"] [data-testid="stRadio"] label {
        border-radius: 8px;
        padding: 3px 7px;
    }
    section[data-testid="stSidebar"] [data-testid="stRadio"] label:hover {
        background: #E2EBF6;
    }
    @media (max-width: 768px) {
        .block-container {
            padding: 1.25rem 1rem 2rem;
        }
        h1 { font-size: 1.65rem; }
    }
    @media (prefers-reduced-motion: reduce) {
        *, *::before, *::after {
            transition-duration: 0.01ms !important;
        }
    }
    </style>
    """,
    unsafe_allow_html=True,
)


@st.cache_data(ttl=300)
def load_processed() -> dict[str, pd.DataFrame]:
    # Try PostgreSQL first because that is the normal database setup.
    tables = {
        "historical": "processed_historical_covid",
        "county": "processed_county_covid",
        "employment": "processed_employment",
        "integrated": "integrated_quarterly",
    }
    try:
        if os.getenv("TEAMX_LOCAL") == "1":
            raise RuntimeError("local mode selected")
        engine = create_engine(DATABASE_URL, pool_pre_ping=True)
        with engine.connect():
            pass
    except Exception as error:
        sqlite_path = PROJECT_ROOT / "results" / "covid_analytics.sqlite"
        if not sqlite_path.exists():
            raise RuntimeError(
                "Processed data was not found. "
                "Run `py -m teamx.run_pipeline` first."
            ) from error
        engine = create_engine(f"sqlite:///{sqlite_path}", pool_pre_ping=True)

    try:
        missing = []
        with engine.connect() as connection:
            for table in tables.values():
                if engine.dialect.name == "sqlite":
                    exists = connection.execute(
                        text(
                            "SELECT COUNT(*) FROM sqlite_master "
                            "WHERE type='table' AND name=:name"
                        ),
                        {"name": table},
                    ).scalar_one()
                else:
                    exists = connection.execute(
                        text(
                            "SELECT COUNT(*) FROM information_schema.tables "
                            "WHERE table_schema='public' AND table_name=:name"
                        ),
                        {"name": table},
                    ).scalar_one()
                if not exists:
                    missing.append(table)
        if missing:
            raise RuntimeError(
                f"Processed tables are missing: {', '.join(missing)}. "
                "Run `py -m teamx.run_pipeline` first."
            )

        return {
            name: pd.read_sql(f'SELECT * FROM "{table}"', engine)
            for name, table in tables.items()
        }
    finally:
        engine.dispose()


def prepare_data(data: dict[str, pd.DataFrame]):
    # Dates should be real date values before we compare or filter them.
    historical = data["historical"].copy()
    county = data["county"].copy()
    employment = data["employment"].copy()
    integrated = data["integrated"].copy()

    historical["extract"] = pd.to_datetime(
        historical["extract"], utc=True, errors="coerce"
    )
    county["date_time_stamp"] = pd.to_datetime(
        county["date_time_stamp"], errors="coerce"
    )
    employment["quarter_date"] = pd.to_datetime(
        employment["quarter_date"], errors="coerce"
    )
    return historical, county, employment, integrated


def national_employment(employment: pd.DataFrame) -> pd.DataFrame:
    return (
        employment[
            (employment["sex"] == "-")
            & (employment["education"] == "-")
            & (employment["age_group"] == "-")
        ]
        .dropna(subset=["employment_rate"])
        .sort_values("quarter_date")
    )


def gender_employment(employment: pd.DataFrame) -> pd.DataFrame:
    frame = (
        employment[
            employment["sex"].isin(["1", "2"])
            & (employment["education"] == "-")
            & (employment["age_group"] == "-")
        ]
        .dropna(subset=["employment_rate"])
        .copy()
    )
    frame["Gender"] = frame["sex"].map({"1": "Male", "2": "Female"})
    return frame


def latest_county_snapshot(
    county: pd.DataFrame, selected_date
) -> pd.DataFrame:
    frame = county[
        county["date_time_stamp"] < pd.Timestamp(selected_date) + pd.Timedelta(days=1)
    ].copy()
    if frame.empty:
        return frame
    frame = (
        frame.sort_values(["countyname", "date_time_stamp"])
        .groupby("countyname", as_index=False)
        .tail(1)
    )
    return frame


def add_source(fig, source: str):
    fig.update_layout(
        margin=dict(l=12, r=12, t=56, b=45),
        font=dict(
            family="Segoe UI, Arial, sans-serif", color=SECONDARY_NAVY, size=12
        ),
        title_font=dict(color=NAVY, size=17),
        paper_bgcolor="#FFFFFF",
        plot_bgcolor="#FFFFFF",
        meta={"source": source},
    )
    fig.update_xaxes(showgrid=True, gridcolor="#E9EFF5", zeroline=False)
    fig.update_yaxes(showgrid=True, gridcolor="#E9EFF5", zeroline=False)
    return fig


def kpi_card(label, value, note=""):
    st.metric(label, value, help=note or None)


def download_csv(
    frame: pd.DataFrame, filename: str, label: str = "Download filtered CSV"
):
    st.download_button(
        label,
        data=frame.to_csv(index=False).encode("utf-8"),
        file_name=filename,
        mime="text/csv",
        key=filename,
    )


def safe_correlation(x, y, method="pearson"):
    # At least three useful pairs are needed before we calculate a correlation.
    frame = pd.DataFrame({"x": x, "y": y}).dropna()
    if len(frame) < 3 or frame["x"].nunique() < 2 or frame["y"].nunique() < 2:
        return None, None, len(frame)
    if method == "spearman":
        result = spearmanr(frame["x"], frame["y"])
    else:
        result = pearsonr(frame["x"], frame["y"])
    return float(result.statistic), float(result.pvalue), len(frame)


try:
    # Get the processed tables once.
    # Show a clear message if the pipeline has not been run.
    data = load_processed()
    historical, county, employment, integrated = prepare_data(data)
except Exception as exc:
    st.error("Processed tables could not be loaded. Run the pipeline first.")
    # Avoid exposing connection details in the dashboard.
    st.caption("Check your local database configuration and pipeline output.")
    st.stop()

national = national_employment(employment)
gender = gender_employment(employment)

available_dates = pd.concat(
    [
        historical["extract"].dt.tz_localize(None),
        county["date_time_stamp"],
        employment["quarter_date"],
    ],
    ignore_index=True,
).dropna()
global_min_date = available_dates.min().date()
global_max_date = available_dates.max().date()

st.sidebar.title("Ireland COVID-19")
st.sidebar.caption("COVID-19 data analytics")
st.sidebar.divider()
page = st.sidebar.radio(
    "Sections",
    [
        "Overview",
        "Healthcare Impact",
        "Employment Impact",
        "County Impact",
        "Combined COVID-19 Impact",
    ],
)

with st.sidebar.expander("Filters", expanded=False):
    if st.button("Reset filters"):
        for key in (
            "analysis_dates",
            "healthcare_dates",
            "county_filter",
            "county_snapshot_date",
            "employment_gender",
            "employment_ages",
            "employment_education",
        ):
            st.session_state.pop(key, None)
        st.rerun()

    date_range = st.date_input(
        "Analysis date range",
        value=(global_min_date, global_max_date),
        min_value=global_min_date,
        max_value=global_max_date,
        key="analysis_dates",
    )
    if not isinstance(date_range, (tuple, list)):
        date_range = (date_range, date_range)
    elif len(date_range) == 0:
        date_range = (global_min_date, global_max_date)
    elif len(date_range) == 1:
        date_range = (date_range[0], date_range[0])

    if page == "County Impact":
        county_options = sorted(county["countyname"].dropna().unique())
        selected_counties = st.multiselect(
            "Counties",
            county_options,
            default=county_options[:5],
            key="county_filter",
        )
        filtered_county_dates = county.loc[
            county["date_time_stamp"].dt.date.between(
                date_range[0], date_range[1]
            ),
            "date_time_stamp",
        ]
        if not filtered_county_dates.empty:
            snapshot_min = filtered_county_dates.min().date()
            snapshot_max = filtered_county_dates.max().date()
            if "county_snapshot_date" in st.session_state and not snapshot_min <= st.session_state["county_snapshot_date"] <= snapshot_max:
                st.session_state["county_snapshot_date"] = snapshot_max
            selected_county_date = st.date_input(
                "Snapshot date",
                value=snapshot_max,
                min_value=snapshot_min,
                max_value=snapshot_max,
                key="county_snapshot_date",
            )
        else:
            selected_county_date = date_range[1]
    elif page == "Employment Impact":
        gender_options = st.multiselect(
            "Gender",
            ["Male", "Female"],
            default=["Male", "Female"],
            key="employment_gender",
        )
        age_options = sorted(
            employment.loc[employment["age_group"] != "-", "age_group_label"]
            .dropna()
            .loc[lambda labels: labels != "25 - 54 years"]
            .unique()
        )
        selected_ages = st.multiselect(
            "Age group",
            age_options,
            default=[],
            key="employment_ages",
        )
        education_options = sorted(
            employment.loc[employment["education"] != "-", "education_label"]
            .dropna()
            .unique()
        )
        selected_education = st.multiselect(
            "Education level",
            education_options,
            default=[],
            key="employment_education",
        )

start_date, end_date = date_range
start_utc = pd.Timestamp(start_date, tz="UTC")
end_utc_exclusive = pd.Timestamp(end_date, tz="UTC") + pd.Timedelta(days=1)
start_naive = pd.Timestamp(start_date)
end_naive_exclusive = pd.Timestamp(end_date) + pd.Timedelta(days=1)

historical_filtered = historical[
    (historical["extract"] >= start_utc)
    & (historical["extract"] < end_utc_exclusive)
].copy()
county_dates_filtered = county[
    (county["date_time_stamp"] >= start_naive)
    & (county["date_time_stamp"] < end_naive_exclusive)
].copy()
employment_filtered = employment[
    (employment["quarter_date"] >= start_naive)
    & (employment["quarter_date"] < end_naive_exclusive)
].copy()
national_filtered = national[
    (national["quarter_date"] >= start_naive)
    & (national["quarter_date"] < end_naive_exclusive)
].copy()
gender_filtered = gender[
    (gender["quarter_date"] >= start_naive)
    & (gender["quarter_date"] < end_naive_exclusive)
].copy()
integrated_dates = pd.PeriodIndex(integrated["quarter"], freq="Q").start_time
integrated_filtered = integrated[
    (integrated_dates >= start_naive)
    & (integrated_dates < end_naive_exclusive)
].copy()


if page == "Overview":
    # This page gives people a quick summary of all three areas.
    st.title("Ireland During COVID-19")

    latest = (
        national_filtered.iloc[-1] if not national_filtered.empty else None
    )
    peak_icu = (
        historical_filtered.loc[historical_filtered["ncovidconf"].idxmax()]
        if historical_filtered["ncovidconf"].notna().any()
        else None
    )
    county_count = county_dates_filtered["countyname"].nunique()

    c1, c2, c3, c4 = st.columns(4)
    with c1:
        kpi_card(
            "Selected-period average",
            f"{national_filtered['employment_rate'].mean():.1f}%"
            if not national_filtered.empty
            else "N/A",
            "Employment rate across the selected date range",
        )
    with c2:
        kpi_card(
            "Latest employment rate",
            f"{latest['employment_rate']:.1f}%"
            if latest is not None
            else "N/A",
            str(latest["quarter"]) if latest is not None else "",
        )
    with c3:
        kpi_card(
            "Peak healthcare measure",
            f"{peak_icu['ncovidconf']:,.0f}"
            if peak_icu is not None
            else "N/A",
            str(peak_icu["extract"].date()) if peak_icu is not None else "",
        )
    with c4:
        kpi_card("Counties in range", f"{county_count:,}")

    employment_tab, healthcare_tab, county_tab = st.tabs(
        ["Employment", "Healthcare", "County snapshot"]
    )
    with employment_tab:
        st.subheader("Employment trend")
        fig = px.line(
            national_filtered,
            x="quarter_date",
            y="employment_rate",
            markers=True,
            labels={
                "quarter_date": "Quarter",
                "employment_rate": "Employment rate (%)",
            },
            hover_data=["quarter"],
        )
        fig.update_traces(line_color=TEAL, line_width=3)
        fig.add_vrect(
            x0="2020-01-01",
            x1="2021-06-30",
            fillcolor=PURPLE,
            opacity=0.08,
            line_width=0,
            annotation_text="Pandemic period",
            annotation_position="top left",
        )
        fig.update_layout(
            template="plotly_white",
            height=420,
            hovermode="x unified",
            xaxis_title="Quarter",
            yaxis_title="Employment rate (%)",
            legend=dict(orientation="h", y=1.08),
        )
        add_source(fig, "CSO QLF50")
        st.plotly_chart(fig, width="stretch")
        download_csv(national_filtered, "employment_selected_range.csv")
    with healthcare_tab:
        st.subheader("Healthcare activity")
        health_monthly = (
            historical_filtered.set_index("extract")[["ncovidconf"]]
            .resample("ME")
            .mean()
            .reset_index()
        )
        fig = px.line(
            health_monthly,
            x="extract",
            y="ncovidconf",
            labels={"extract": "Date", "ncovidconf": "Source measure"},
            hover_data={"extract": "|%B %Y", "ncovidconf": ":,.1f"},
        )
        fig.update_traces(line_color=PURPLE, line_width=3)
        fig.update_layout(
            template="plotly_white",
            height=420,
            hovermode="x unified",
            title="Monthly healthcare source measure",
        )
        add_source(fig, "NOCA ICU-BIS")
        st.plotly_chart(fig, width="stretch")
        download_csv(historical_filtered, "healthcare_selected_range.csv")
    with county_tab:
        st.subheader("Latest county snapshot in range")
        overview_snapshot = latest_county_snapshot(
            county_dates_filtered, end_date
        )
        if overview_snapshot.empty:
            st.info("No county observations are available in this date range.")
        else:
            top_counties = overview_snapshot.nlargest(
                10, "confirmed_covid_19_cases_cumulative"
            ).sort_values("confirmed_covid_19_cases_cumulative")
            fig = px.bar(
                top_counties,
                x="confirmed_covid_19_cases_cumulative",
                y="countyname",
                orientation="h",
                labels={
                    "confirmed_covid_19_cases_cumulative": "Cumulative cases",
                    "countyname": "County",
                },
                hover_data=["cases_per_1000"],
            )
            fig.update_traces(marker_color=CORAL)
            fig.update_layout(
                template="plotly_white",
                height=460,
                title=f"Top 10 counties at {end_date}",
            )
            add_source(fig, "County COVID-19 statistics")
            st.plotly_chart(fig, width="stretch")
            download_csv(
                overview_snapshot, "county_snapshot_selected_range.csv"
            )
    st.caption(
        "Sources: CSO QLF50, NOCA ICU-BIS and county statistics. "
        "Employment is not healthcare employment. "
        "Association does not imply causation."
    )


elif page == "Healthcare Impact":
    # This page focuses on the historical healthcare source fields.
    st.title("Healthcare Impact")

    measure_labels = {
        "ncovidconf": "ncovidconf",
        "ndischcovidconf": "ndischcovidconf",
        "adcconf": "adcconf",
    }
    measure = st.selectbox(
        "Measure",
        list(measure_labels),
        format_func=lambda x: measure_labels[x],
    )
    daily = historical_filtered.dropna(subset=["extract", measure])
    peak = daily.loc[daily[measure].idxmax()] if not daily.empty else None
    c1, c2, c3 = st.columns(3)
    c1.metric("Selected measure", measure)
    c2.metric(
        "Average in range",
        f"{daily[measure].mean():,.1f}" if not daily.empty else "N/A",
    )
    c3.metric(
        "Peak in range",
        f"{peak[measure]:,.0f}" if peak is not None else "N/A",
        str(peak["extract"].date()) if peak is not None else None,
    )

    trend_tab, detail_tab, data_tab = st.tabs(
        ["Selected measure", "Compare measures", "Filtered data"]
    )
    with trend_tab:
        fig = px.line(
            daily,
            x="extract",
            y=measure,
            labels={"extract": "Date", measure: "Source value"},
            hover_data={"extract": "|%d %b %Y", measure: ":,.1f"},
        )
        fig.update_traces(line_color=PURPLE, line_width=2.5)
        fig.update_layout(
            template="plotly_white",
            height=460,
            title=f"Daily {measure}",
            hovermode="x unified",
        )
        add_source(fig, "NOCA ICU-BIS historical dataset")
        st.plotly_chart(fig, width="stretch")

    with detail_tab:
        monthly = (
            historical_filtered.set_index("extract")[
                ["ncovidconf", "ndischcovidconf", "adcconf"]
            ]
            .resample("ME")
            .mean()
            .reset_index()
        )
        fig = px.line(
            monthly,
            x="extract",
            y=["ncovidconf", "ndischcovidconf", "adcconf"],
            labels={
                "extract": "Month",
                "value": "Monthly average",
                "variable": "Field",
            },
            color_discrete_map={
                "ncovidconf": TEAL,
                "ndischcovidconf": PURPLE,
                "adcconf": CORAL,
            },
        )
        fig.update_layout(
            template="plotly_white",
            height=440,
            title="Monthly averages by source field",
            hovermode="x unified",
        )
        add_source(fig, "NOCA ICU-BIS historical dataset")
        st.plotly_chart(fig, width="stretch")

        quarterly = (
            daily.assign(
                quarter=(
                    daily["extract"]
                    .dt.tz_localize(None)
                    .dt.to_period("Q")
                    .astype(str)
                )
            )
            .groupby("quarter", as_index=False)[measure]
            .mean()
        )
        fig = px.bar(
            quarterly,
            x="quarter",
            y=measure,
            labels={"quarter": "Quarter", measure: "Quarterly average"},
            hover_data={measure: ":,.1f"},
        )
        fig.update_traces(marker_color=TEAL)
        fig.update_layout(
            template="plotly_white",
            height=390,
            title=f"Quarterly average: {measure}",
        )
        add_source(fig, "NOCA ICU-BIS historical dataset")
        st.plotly_chart(fig, width="stretch")

    with data_tab:
        st.dataframe(daily, width="stretch", hide_index=True)
        download_csv(daily, "healthcare_filtered.csv")

    st.caption(
        "Source: NOCA ICU-BIS. Field definitions are not supplied. "
        "Source column names are retained and should not be interpreted "
        "as total ICU capacity."
    )


elif page == "Employment Impact":
    # This page compares employment by gender, age and education.
    st.title("Employment Impact")

    selected_gender = gender_filtered[
        gender_filtered["Gender"].isin(gender_options)
    ].copy()
    age_frame = (
        employment_filtered[
            (employment_filtered["sex"] == "-")
            & (employment_filtered["education"] == "-")
            & (employment_filtered["age_group"] != "-")
            & (employment_filtered["age_group_label"] != "25 - 54 years")
        ]
        .dropna(subset=["employment_rate"])
        .copy()
    )
    if selected_ages:
        age_frame = age_frame[age_frame["age_group_label"].isin(selected_ages)]
    education_frame = (
        employment_filtered[
            (employment_filtered["sex"] == "-")
            & (employment_filtered["education"] != "-")
            & (employment_filtered["age_group"] == "-")
        ]
        .dropna(subset=["employment_rate"])
        .copy()
    )
    if selected_education:
        education_frame = education_frame[
            education_frame["education_label"].isin(selected_education)
        ]

    latest = (
        national_filtered.iloc[-1] if not national_filtered.empty else None
    )
    c1, c2, c3, c4, c5 = st.columns(5)
    c1.metric(
        "Overall average",
        f"{national_filtered['employment_rate'].mean():.1f}%"
        if not national_filtered.empty
        else "N/A",
    )
    c2.metric(
        "Latest in range",
        f"{latest['employment_rate']:.1f}%" if latest is not None else "N/A",
        str(latest["quarter"]) if latest is not None else None,
    )
    c3.metric(
        "Selected gender average",
        f"{selected_gender['employment_rate'].mean():.1f}%"
        if not selected_gender.empty
        else "N/A",
    )
    c4.metric(
        "Selected age-group average",
        f"{age_frame['employment_rate'].mean():.1f}%"
        if not age_frame.empty
        else "N/A",
        help="Descriptive mean across the displayed age groups and quarters.",
    )
    c5.metric(
        "Selected education average",
        f"{education_frame['employment_rate'].mean():.1f}%"
        if not education_frame.empty
        else "N/A",
        help=(
            "Descriptive mean across the displayed education groups "
            "and quarters."
        ),
    )

    overview_tab, demographic_tab, period_tab, data_tab = st.tabs(
        ["Overview", "Demographics", "Period comparison", "Filtered data"]
    )
    with overview_tab:
        fig = px.line(
            national_filtered,
            x="quarter_date",
            y="employment_rate",
            title="Overall employment rate",
            markers=True,
            labels={
                "quarter_date": "Quarter",
                "employment_rate": "Employment rate (%)",
            },
            hover_data=["quarter"],
        )
        fig.update_traces(line_color=TEAL, line_width=3)
        fig.add_vrect(
            x0="2020-01-01",
            x1="2021-06-30",
            fillcolor=PURPLE,
            opacity=0.09,
            line_width=0,
            annotation_text="Pandemic",
            annotation_position="top left",
        )
        fig.add_vrect(
            x0="2021-07-01",
            x1="2026-12-31",
            fillcolor=TEAL,
            opacity=0.05,
            line_width=0,
            annotation_text="Recovery and later",
            annotation_position="top right",
        )
        fig.update_layout(
            template="plotly_white",
            height=460,
            hovermode="x unified",
        )
        add_source(fig, "CSO QLF50")
        st.plotly_chart(fig, width="stretch")
    with demographic_tab:
        st.subheader("Employment rate by gender")
        fig = px.line(
            selected_gender,
            x="quarter_date",
            y="employment_rate",
            color="Gender",
            markers=True,
            labels={
                "quarter_date": "Quarter",
                "employment_rate": "Employment rate (%)",
            },
            hover_data=["quarter"],
            color_discrete_map={"Male": NAVY, "Female": CORAL},
        )
        fig.update_layout(
            template="plotly_white",
            height=430,
            hovermode="x unified",
        )
        add_source(fig, "CSO QLF50")
        st.plotly_chart(fig, width="stretch")

        pivot = selected_gender.pivot(
            index="quarter", columns="Gender", values="employment_rate"
        )
        if {"Male", "Female"}.issubset(pivot.columns):
            pivot = pivot.dropna()
            pivot["Gender gap (Male - Female)"] = (
                pivot["Male"] - pivot["Female"]
            )
            fig = px.line(
                pivot.reset_index(),
                x="quarter",
                y="Gender gap (Male - Female)",
                markers=True,
                labels={
                    "quarter": "Quarter",
                    "Gender gap (Male - Female)": "Percentage points",
                },
                hover_data={"Gender gap (Male - Female)": ":.1f"},
            )
            fig.update_traces(line_color=PURPLE)
            fig.update_layout(
                template="plotly_white",
                height=380,
                title="Gender gap (male minus female)",
            )
            add_source(fig, "CSO QLF50")
            st.plotly_chart(fig, width="stretch")

        age_pivot = age_frame.pivot(
            index="age_group_label",
            columns="quarter",
            values="employment_rate",
        )
        if age_pivot.empty:
            st.info("No age-group observations match the selected filters.")
        else:
            fig = px.imshow(
                age_pivot,
                aspect="auto",
                color_continuous_scale=["#E8E2F2", PURPLE, NAVY],
                title="Employment rate by age group",
                labels={"color": "Employment rate (%)"},
            )
            fig.update_layout(template="plotly_white", height=470)
            add_source(fig, "CSO QLF50")
            st.plotly_chart(fig, width="stretch")

        education_summary = (
            education_frame.groupby("education_label", as_index=False)[
                "employment_rate"
            ]
            .mean()
            .sort_values("employment_rate")
        )
        if education_summary.empty:
            st.info("No education observations match the selected filters.")
        else:
            fig = px.bar(
                education_summary,
                x="employment_rate",
                y="education_label",
                orientation="h",
                labels={
                    "employment_rate": "Employment rate (%)",
                    "education_label": "Education",
                },
                hover_data={"employment_rate": ":.1f"},
            )
            fig.update_traces(marker_color=TEAL)
            fig.update_layout(
                template="plotly_white",
                height=470,
                title="Average rate by education level",
            )
            add_source(fig, "CSO QLF50")
            st.plotly_chart(fig, width="stretch")
    with period_tab:
        quarters = sorted(national_filtered["quarter"].dropna().unique())
        if not quarters:
            st.info(
                "No employment observations are available in this date range."
            )
        else:
            default_quarter = (
                "2021Q2" if "2021Q2" in quarters else quarters[-1]
            )
            initial_end = st.selectbox(
                "Initial pandemic period ends",
                quarters,
                index=quarters.index(default_quarter),
            )
            pre = national_filtered[national_filtered["quarter"] < "2020Q1"]
            initial = national_filtered[
                (national_filtered["quarter"] >= "2020Q1")
                & (national_filtered["quarter"] <= initial_end)
            ]
            post = national_filtered[
                national_filtered["quarter"] > initial_end
            ]
            pre_avg = pre["employment_rate"].mean()
            initial_avg = initial["employment_rate"].mean()
            post_avg = post["employment_rate"].mean()
            p1, p2, p3 = st.columns(3)
            p1.metric(
                "Pre-pandemic",
                f"{pre_avg:.1f}%" if pd.notna(pre_avg) else "N/A",
            )
            p2.metric(
                "Pandemic period",
                f"{initial_avg:.1f}%" if pd.notna(initial_avg) else "N/A",
            )
            p3.metric(
                "Later / recovery",
                f"{post_avg:.1f}%" if pd.notna(post_avg) else "N/A",
            )
            comparison = pd.DataFrame(
                {
                    "Period": ["Pre-pandemic", "Pandemic", "Later / recovery"],
                    "Average rate": [pre_avg, initial_avg, post_avg],
                }
            )
            fig = px.bar(
                comparison,
                x="Period",
                y="Average rate",
                text="Average rate",
                labels={"Average rate": "Employment rate (%)"},
                color="Period",
                color_discrete_map={
                    "Pre-pandemic": NAVY,
                    "Pandemic": PURPLE,
                    "Later / recovery": TEAL,
                },
            )
            fig.update_traces(texttemplate="%{text:.1f}%")
            fig.update_layout(
                template="plotly_white",
                height=400,
                title="Average employment rate by period",
                showlegend=False,
            )
            add_source(fig, "CSO QLF50")
            st.plotly_chart(fig, width="stretch")
    with data_tab:
        export_frame = employment_filtered.copy()
        if gender_options:
            export_frame = export_frame[
                export_frame["sex_label"].isin(gender_options)
            ]
        if selected_ages:
            export_frame = export_frame[
                export_frame["age_group_label"].isin(selected_ages)
            ]
        if selected_education:
            export_frame = export_frame[
                export_frame["education_label"].isin(selected_education)
            ]
        st.dataframe(export_frame, width="stretch", hide_index=True)
        download_csv(export_frame, "employment_filtered.csv")
    st.caption(
        "Source: CSO QLF50. "
        "Employment rates describe the overall labour market. "
        "Demographic labels reflect the dataset's available categories; "
        "period averages use the selected date range."
    )


elif page == "County Impact":
    # This page shows county counts and population-adjusted values.
    st.title("County Impact")

    county_filtered = county_dates_filtered[
        county_dates_filtered["countyname"].isin(selected_counties)
    ].copy()
    snapshot = latest_county_snapshot(county_filtered, selected_county_date)
    top_county = (
        snapshot.nlargest(1, "confirmed_covid_19_cases_cumulative").iloc[0]
        if not snapshot.empty
        else None
    )
    c1, c2, c3 = st.columns(3)
    c1.metric("Selected counties", f"{len(selected_counties):,}")
    c2.metric(
        "Top county in snapshot",
        str(top_county["countyname"]) if top_county is not None else "N/A",
    )
    c3.metric(
        "Cumulative cases",
        f"{top_county['confirmed_covid_19_cases_cumulative']:,.0f}"
        if top_county is not None
        else "N/A",
        str(selected_county_date),
    )

    snapshot_tab, trend_tab, adjusted_tab, data_tab = st.tabs(
        [
            "Snapshot comparison",
            "County trends",
            "Population adjusted",
            "Filtered data",
        ]
    )
    with snapshot_tab:
        if snapshot.empty:
            st.info("No county observations match the selected date range.")
        else:
            top10 = snapshot.nlargest(
                10, "confirmed_covid_19_cases_cumulative"
            ).sort_values("confirmed_covid_19_cases_cumulative")
            bottom10 = snapshot.nsmallest(
                10, "confirmed_covid_19_cases_cumulative"
            ).sort_values("confirmed_covid_19_cases_cumulative")
            c1, c2 = st.columns(2)
            with c1:
                fig = px.bar(
                    top10,
                    x="confirmed_covid_19_cases_cumulative",
                    y="countyname",
                    orientation="h",
                    labels={
                        CUMULATIVE_CASES_COLUMN: "Cumulative cases",
                        "countyname": "County",
                    },
                    hover_data=["cases_per_1000"],
                )
                fig.update_traces(marker_color=TEAL)
                fig.update_layout(
                    template="plotly_white",
                    height=470,
                    title=f"Highest counts at {selected_county_date}",
                )
                add_source(fig, "COVID-19 County Statistics")
                st.plotly_chart(fig, width="stretch")
            with c2:
                fig = px.bar(
                    bottom10,
                    x="confirmed_covid_19_cases_cumulative",
                    y="countyname",
                    orientation="h",
                    labels={
                        CUMULATIVE_CASES_COLUMN: "Cumulative cases",
                        "countyname": "County",
                    },
                    hover_data=["cases_per_1000"],
                )
                fig.update_traces(marker_color=PURPLE)
                fig.update_layout(
                    template="plotly_white",
                    height=470,
                    title=f"Lowest counts at {selected_county_date}",
                )
                add_source(fig, "COVID-19 County Statistics")
                st.plotly_chart(fig, width="stretch")
    with trend_tab:
        if county_filtered.empty:
            st.info(
                "Select one or more counties with data in this date range."
            )
        else:
            fig = px.line(
                county_filtered,
                x="date_time_stamp",
                y="confirmed_covid_19_cases_cumulative",
                color="countyname",
                labels={
                    "date_time_stamp": "Date",
                    "confirmed_covid_19_cases_cumulative": "Cumulative cases",
                    "countyname": "County",
                },
                hover_data={"date_time_stamp": "|%d %b %Y"},
                color_discrete_sequence=[
                    NAVY,
                    TEAL,
                    PURPLE,
                    CORAL,
                    GREEN,
                    SECONDARY_NAVY,
                ],
            )
            fig.update_layout(
                template="plotly_white",
                height=500,
                title="Cumulative confirmed cases by county",
                hovermode="x unified",
            )
            add_source(fig, "COVID-19 County Statistics")
            st.plotly_chart(fig, width="stretch")
    with adjusted_tab:
        if snapshot.empty:
            st.info("No county observations match the selected date range.")
        else:
            snapshot_valid = snapshot.dropna(
                subset=[
                    "cases_per_1000",
                    "confirmed_covid_19_cases_cumulative",
                ]
            )
            fig = px.bar(
                snapshot_valid.sort_values("cases_per_1000", ascending=False),
                x="cases_per_1000",
                y="countyname",
                orientation="h",
                labels={
                    "cases_per_1000": "Cumulative cases per 1,000 people",
                    "countyname": "County",
                },
                hover_data=["confirmed_covid_19_cases_cumulative"],
            )
            fig.update_traces(marker_color=CORAL)
            fig.update_layout(
                template="plotly_white",
                height=500,
                title=f"Population-adjusted cases at {selected_county_date}",
            )
            add_source(fig, "County COVID-19 data and Census 2016 population")
            st.plotly_chart(fig, width="stretch")
    with data_tab:
        st.dataframe(county_filtered, width="stretch", hide_index=True)
        download_csv(county_filtered, "county_filtered.csv")
    st.caption(
        "Source: COVID-19 County Statistics and Census 2016 population. "
        "Counts are "
        "cumulative snapshots, not daily cases."
    )


elif page == "Combined COVID-19 Impact":
    # This page compares the healthcare and employment measures by quarter.
    st.title("Combined COVID-19 Impact")

    combined = integrated_filtered.dropna(
        subset=["ncovidconf_mean", "employment_rate_all"]
    ).copy()
    trends_tab, relationship_tab, data_tab = st.tabs(
        ["Quarterly trends", "Relationship", "Filtered data"]
    )
    with trends_tab:
        if combined.empty:
            st.info(
                "There are no overlapping non-null quarterly observations."
            )
        else:
            fig = go.Figure()
            fig.add_trace(
                go.Scatter(
                    x=combined["quarter"],
                    y=combined["ncovidconf_mean"],
                    name="Mean healthcare source value",
                    mode="lines+markers",
                    line=dict(color=PURPLE, width=3),
                    hovertemplate=(
                        "Quarter %{x}<br>"
                        "Mean source value %{y:,.1f}<extra></extra>"
                    ),
                )
            )
            fig.update_layout(
                template="plotly_white",
                height=420,
                title="Quarterly healthcare source measure",
                xaxis_title="Quarter",
                yaxis_title="Quarterly mean",
            )
            add_source(fig, "NOCA ICU-BIS historical dataset")
            st.plotly_chart(fig, width="stretch")

            fig = px.line(
                combined,
                x="quarter",
                y="employment_rate_all",
                title="Employment rate",
                markers=True,
                labels={
                    "quarter": "Quarter",
                    "employment_rate_all": "Employment rate (%)",
                },
                hover_data={"employment_rate_all": ":.1f"},
            )
            fig.update_traces(line_color=TEAL)
            fig.update_layout(template="plotly_white", height=420)
            add_source(fig, "CSO QLF50")
            st.plotly_chart(fig, width="stretch")
    with relationship_tab:
        if combined.empty:
            st.info(
                "There are no overlapping non-null quarterly observations."
            )
        else:
            compare_method = st.radio(
                "Correlation method",
                ["Pearson", "Spearman"],
                horizontal=True,
            )
            coefficient, p_value, sample_size = safe_correlation(
                combined["ncovidconf_mean"],
                combined["employment_rate_all"],
                compare_method.lower(),
            )
            c1, c2, c3 = st.columns(3)
            c1.metric(
                "Correlation",
                f"{coefficient:.3f}" if coefficient is not None else "N/A",
            )
            c2.metric(
                "P-value", f"{p_value:.4f}" if p_value is not None else "N/A"
            )
            c3.metric("Valid sample", f"{sample_size}")

            fig = px.scatter(
                combined,
                x="ncovidconf_mean",
                y="employment_rate_all",
                title="Healthcare source measure and employment",
                hover_data=["quarter"],
                labels={
                    "ncovidconf_mean": "Mean quarterly source value",
                    "employment_rate_all": "Employment rate (%)",
                },
            )
            fig.update_traces(
                marker=dict(size=10, color=PURPLE),
                hovertemplate=(
                    "Quarter %{customdata[0]}<br>"
                    "Healthcare %{x:,.1f}<br>"
                    "Employment %{y:.1f}%<extra></extra>"
                ),
            )
            fig.update_layout(template="plotly_white", height=430)
            add_source(fig, "NOCA ICU-BIS and CSO QLF50")
            st.plotly_chart(fig, width="stretch")
    with data_tab:
        st.dataframe(integrated_filtered, width="stretch", hide_index=True)
        download_csv(integrated_filtered, "combined_filtered.csv")
    st.caption(
        "Sources: NOCA ICU-BIS and CSO QLF50. "
        "Correlations and p-values are exploratory; quarterly observations may be autocorrelated. "
        "healthcare data begins in March 2020."
    )
