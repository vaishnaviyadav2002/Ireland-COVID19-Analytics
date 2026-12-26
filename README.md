# COVID-19 in Ireland: Regional Trends, Healthcare Activity and Employment Analysis

## Project overview

This MSc Data Analytics group coursework project (Group 11, National College of Ireland) uses real historical COVID-19, county-level COVID-19 and quarterly Irish employment datasets. It demonstrates ingestion, database storage, preprocessing, integration, descriptive analysis, time-series analysis, visualisation and an interactive Streamlit dashboard.

The analysis is descriptive and exploratory. Correlations and trends do not establish that COVID-19 caused employment changes.

## Highlights

| Pipeline result | Verified value |
|---|---:|
| ICU-BIS time-series observations | 2,067 |
| HPSC county records | 35,204 across 26 counties |
| QLF50 JSON-Stat cells | 6,138 |
| Integrated quarterly rows | 31 |
| Generated charts | 12 |
| Automated checks | 5/5 passed |

**Selected findings from the supplied data:** Dublin recorded the highest cumulative county count in the final available snapshot (512,494). The national employment rate fell from 75.5% in 2019 Q4 to 68.8% in 2020 Q2 and reached 80.9% in 2026 Q3. The Pearson correlation between the quarterly mean ICU source metric and employment rate is −0.610 across 24 complete pairs. These results are descriptive rather than causal.

## Architecture

```mermaid
flowchart LR
  A[NOCA ICU-BIS CSV] --> D[SQL raw tables]
  B[HPSC county CSV] --> D
  C[CSO QLF50 JSON] --> E[MongoDB or local JSON]
  D --> F[Python cleaning and validation]
  E --> F
  F --> G[Processed SQL tables]
  G --> H[Quarterly integration]
  H --> I[Analysis and CSV/JSON outputs]
  H --> J[Streamlit dashboard]
  I --> K[Charts]
```

Local mode uses SQLite and the supplied JSON snapshot; PostgreSQL and MongoDB remain optional for the full database architecture.

## Objectives

- Examine historical Irish COVID-19 trends.
- Compare cumulative confirmed cases across counties.
- Examine healthcare activity over time.
- Compare employment rates before, during and after the pandemic.
- Compare employment rates by gender, age group and education level.
- Describe quarterly relationships between COVID-19 activity and employment.

## Datasets

The supplied original dataset snapshots are preserved in `data/raw/`:

| Dataset | Original file | Records |
|---|---|---:|
| NOCA ICU-BIS historical COVID-19 time series | `COVID-19_NOCA_ICUBIS_Historic_Time_Series.csv` | 2,067 |
| HPSC county COVID-19 statistics | `Covid19CountyStatisticsHPSCIreland.csv` | 35,204 |
| Central Statistics Office (CSO), QLF50 quarterly employment rate JSON-Stat | `QLF50.json` | 6,138 values |

The county fields for deaths and recovered cases are entirely empty and are excluded from analysis. Missing population-proportion values, missing discharge values and JSON null employment values are preserved as null. The project does not replace them with zero.

### Source attribution and reuse

- [COVID-19 – NOCA ICU-BIS Historic Time Series](https://data.gov.ie/dataset/covid19-noca-icubis-historic-time-series), Department of Health; data provided by the National Office of Clinical Audit (NOCA). Licensed under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/).
- [COVID-19 HPSC County Statistics Historic Data](https://data.gov.ie/dataset/covid19-county-statistics-hpsc-ireland), Health Protection Surveillance Centre; licensed under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/).
- [CSO Labour Force Survey Q3 2026, dataset QLF50](https://www.cso.ie/en/releasesandpublications/ep/p-lfs/labourforcesurveyquarter32026/data/), Central Statistics Office, Ireland. CSO statistics are published under [Creative Commons Attribution](https://www.cso.ie/en/aboutus/lgdp/csodatapolicies/csodisseminationpolicy/).

Raw files are retained as supplied. Processed data and charts include analytical transformations and aggregation; they are independent coursework outputs, not official statistics or endorsements.

## Quick start (no external databases required)

Use Python 3.12. In the repository root:

```bash
git clone https://github.com/vaishnaviyadav2002/Ireland-COVID19-Analytics.git
cd Ireland-COVID19-Analytics
python -m venv .venv
# Linux/macOS: source .venv/bin/activate
# Windows PowerShell: .venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python -m teamx.run_pipeline --local
python -m streamlit run teamx/dashboard.py
```

The pipeline generates a fresh local SQLite database. The dashboard automatically falls back to it if PostgreSQL is unavailable. To force the dashboard to use SQLite, set the environment variable `TEAMX_LOCAL=1` before launching.

Run the automated source, integration and dashboard checks after generating the database:

```bash
# With TEAMX_LOCAL=1 set in the environment:
python -m unittest discover -s tests -v
```

## Technologies

- Python
- PostgreSQL
- MongoDB
- Pandas and NumPy
- SQLAlchemy and PyMongo
- SciPy and Statsmodels
- Matplotlib, Seaborn and Plotly
- Streamlit
- python-dotenv

## Folder structure

```text
project/
├── README.md
├── requirements.txt
├── TESTING.md
├── tests/
│   └── test_project.py
├── .env.example
├── data/
│   ├── raw/
│   └── sample/
├── sql/
│   └── create_tables.sql
├── teamx/
│   ├── __init__.py
│   ├── run_pipeline.py
│   ├── ingestion.py
│   ├── preprocessing.py
│   ├── storage.py
│   ├── analysis.py
│   ├── visualisation.py
│   └── dashboard.py
└── results/
    ├── figures/
    └── outputs/
```

## PostgreSQL setup

Install PostgreSQL locally and create a database named `covid_analytics`. Example Windows connection:

```text
postgresql+psycopg://postgres:YOUR_PASSWORD@localhost:5432/covid_analytics
```

The pipeline creates the required raw and processed tables automatically.

## MongoDB setup

Install MongoDB locally and start it on `mongodb://localhost:27017`. The pipeline stores the complete QLF50 JSON document in the `qlf50_original` collection.

## Python setup

Open the `repository` project root and use a virtual environment:

```powershell
py -m venv .venv
.venv\Scripts\Activate.ps1
py -m pip install -r requirements.txt
```

Create `.env` from `.env.example` and replace the example password:

```powershell
Copy-Item .env.example .env
```

```text
POSTGRES_URL=postgresql+psycopg://postgres:YOUR_PASSWORD@localhost:5432/covid_analytics
MONGO_URL=mongodb://localhost:27017
MONGO_DB=covid_analytics
```

Do not commit `.env` or passwords.

## Run the pipeline

From `repository`:

```powershell
py -m teamx.run_pipeline
```

The pipeline checks both databases, applies SQL setup, ingests raw data, retrieves records from the databases, preprocesses them, saves processed tables, creates the integrated table, runs analysis and generates charts.

PostgreSQL and MongoDB are used when those services are running. If PostgreSQL is unavailable, the pipeline uses `results/covid_analytics.sqlite`. If MongoDB is unavailable, it loads the original local `data/raw/QLF50.json` file instead. This fallback keeps the project runnable on a standard laptop and preserves the required database code paths.

## Run the dashboard

```powershell
py -m streamlit run teamx/dashboard.py
```

The dashboard reads processed tables from PostgreSQL, or uses the processed SQLite
database when PostgreSQL is unavailable. Run the pipeline first if neither source
contains the processed tables.

The dashboard has five sections: overview, healthcare impact, employment impact,
county impact and combined impact. Its field labels preserve the supplied source
abbreviations. The ICU CSV does not include metadata that distinguishes `adcconf`
as an admissions field, so no unsupported admissions meaning is claimed.

## Database architecture

PostgreSQL tables:

- `raw_historical_covid`
- `raw_county_covid`
- `processed_historical_covid`
- `processed_county_covid`
- `processed_employment`
- `integrated_quarterly`

MongoDB collection:

- `qlf50_original`

Raw inserts are rerunnable: raw PostgreSQL tables are replaced safely and the MongoDB document is replaced using its stable `_id`.

## Processing methodology

- Historical dates are parsed as UTC timestamps and date features are created.
- County names are trimmed and title-cased.
- County cumulative values are not summed across dates. Quarterly county statistics use the latest observation per county per quarter.
- Population-adjusted values use cumulative county cases divided by Census 2016 population and scaled per 1,000.
- QLF50 JSON-Stat dimensions are ordered from the cube metadata. The record count is validated against the cube size.
- Employment values remain null where the original JSON contains null.
- Daily COVID observations are aggregated into quarters for the integrated table.
- COVID and employment are joined one-to-one by quarter. Missing periods are retained as null rather than zero.
- The county and employment summary uses an explicit all-categories row where applicable.

## Outputs

![County comparison](results/figures/5_county_comparison.png)

![Quarterly employment trend](results/figures/10_quarterly_employment.png)


PNG charts are written to `results/figures/`. CSV and JSON analytical summaries are written to `results/outputs/`.

## Assumptions and limitations

- County cumulative values should be interpreted as endpoint snapshots, not new daily counts.
- Historical measures have no causal interpretation.
- JSON-Stat null values represent unavailable observations and are not estimated.
- The date ranges and population field refer to the supplied source data.
- Quarterly aggregation may include partial reporting quarters. Correlations (and dashboard p-values) are exploratory because quarterly observations can be serially correlated.
- The ICU source values are not incident community cases. Summing repeated daily stock observations is not a count of unique people.
- The dataset snapshots are retained for reproducibility under the source terms linked above. This is Group 11 coursework; the repository does not claim sole authorship or grant a license to the original group code.
- Population-adjusted comparisons should be interpreted as exploratory, not as rate-standardised epidemiological estimates.
