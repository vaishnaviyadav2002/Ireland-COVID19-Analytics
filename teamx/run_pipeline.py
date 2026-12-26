import argparse
import logging
from pathlib import Path

import pandas as pd
from sqlalchemy import create_engine

from .ingestion import (
    connect_mongodb,
    connect_postgres,
    ingest_original_json,
    ingest_raw,
    read_csv_sources,
    read_json_source,
    retrieve_raw,
)
from .preprocessing import (
    preprocess_county,
    preprocess_employment,
    preprocess_historical,
)
from .storage import (
    build_integrated_quarterly,
    retrieve_processed,
    save_processed,
)
from .analysis import run_analysis
from .visualisation import generate_charts


PROJECT_ROOT = Path(__file__).resolve().parents[1]
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(message)s",
)
LOGGER = logging.getLogger(__name__)


def main(local=False):
    # PostgreSQL is preferred, but SQLite keeps the project usable on a laptop.
    LOGGER.info("Step 1: Checking PostgreSQL and MongoDB connections")
    mongo_client = None
    mongo_db = None
    try:
        if local:
            raise RuntimeError("local mode selected")
        engine = connect_postgres()
        LOGGER.info("PostgreSQL connection is available")
    except Exception as error:
        LOGGER.warning(
            "Using local SQLite storage (%s)", type(error).__name__
        )
        sqlite_path = PROJECT_ROOT / "results" / "covid_analytics.sqlite"
        sqlite_path.parent.mkdir(parents=True, exist_ok=True)
        engine = create_engine(f"sqlite:///{sqlite_path}", pool_pre_ping=True)

    try:
        if local:
            raise RuntimeError("local mode selected")
        mongo_client, mongo_db = connect_mongodb()
        LOGGER.info("MongoDB connection is available")
    except Exception as error:
        mongo_count = None
        LOGGER.warning(
            "Using local JSON source (%s)", type(error).__name__
        )

    LOGGER.info("Step 2: Applying SQL setup")
    if engine.dialect.name != "sqlite":
        sql_file = PROJECT_ROOT / "sql" / "create_tables.sql"
        from sqlalchemy import text

        with engine.begin() as connection:
            for statement in sql_file.read_text(encoding="utf-8").split(";"):
                if statement.strip():
                    connection.execute(text(statement))
    else:
        LOGGER.info("Using SQLite; external SQL setup is not required")

    LOGGER.info("Step 3: Ingesting original datasets")
    historical_raw, county_raw = read_csv_sources()
    json_document = read_json_source()

    # Send the three datasets to their database locations.
    ingest_raw(engine, historical_raw, county_raw)
    if mongo_db is not None:
        mongo_count = ingest_original_json(mongo_db, json_document)
    else:
        mongo_count = None

    LOGGER.info("Step 4: Verifying raw database counts")
    from sqlalchemy import text

    with engine.connect() as connection:
        pg_historical = connection.execute(
            text("SELECT COUNT(*) FROM raw_historical_covid")
        ).scalar_one()
        pg_county = connection.execute(
            text("SELECT COUNT(*) FROM raw_county_covid")
        ).scalar_one()
    if pg_historical != len(historical_raw) or pg_county != len(county_raw):
        raise RuntimeError(
            "Raw PostgreSQL counts do not match source CSV counts"
        )
    if mongo_db is not None and mongo_count != 1:
        raise RuntimeError("MongoDB JSON document count is not 1")
    mongo_status = (
        mongo_count
        if mongo_db is not None
        else "local fallback (MongoDB not used)"
    )
    LOGGER.info(
        "Verified raw counts: historical=%s county=%s mongo=%s",
        pg_historical,
        pg_county,
        mongo_status,
    )

    LOGGER.info("Step 5: Retrieving original records from databases")
    pg_historical, pg_county, mongo_document = (
        retrieve_raw(engine, mongo_db)
        if mongo_db is not None
        else (
            pd.read_sql(
                "SELECT * FROM raw_historical_covid ORDER BY objectid", engine
            ),
            pd.read_sql(
                "SELECT * FROM raw_county_covid ORDER BY objectid", engine
            ),
            json_document,
        )
    )

    LOGGER.info("Step 6: Running preprocessing")
    historical, historical_log = preprocess_historical(pg_historical)
    county, county_log = preprocess_county(pg_county)
    employment, employment_log = preprocess_employment(mongo_document)
    LOGGER.info("Historical cleaning: %s", historical_log)
    LOGGER.info("County cleaning: %s", county_log)
    LOGGER.info("Employment cleaning: %s", employment_log)

    LOGGER.info("Step 7: Saving processed datasets")

    # Save cleaned tables for the dashboard and other scripts.
    save_processed(engine, historical, county, employment)

    LOGGER.info("Step 8: Building integrated quarterly dataset")

    # Join the cleaned data by quarter and save the result for analysis.
    build_integrated_quarterly(engine, historical, county, employment)

    LOGGER.info("Step 9: Executing statistical and time-series analysis")
    processed = retrieve_processed(engine)
    analysis_results = run_analysis(
        processed["processed_historical_covid"],
        processed["processed_county_covid"],
        processed["processed_employment"],
        processed["integrated_quarterly"],
    )

    LOGGER.info("Step 10: Generating visualisations")
    chart_paths = generate_charts(
        processed["processed_historical_covid"],
        processed["processed_county_covid"],
        processed["processed_employment"],
        processed["integrated_quarterly"],
    )

    LOGGER.info("Step 11: Analytical outputs exported")
    LOGGER.info("Created %s chart files", len(chart_paths))
    LOGGER.info("Analysis summary: %s", analysis_results["county_comparison"])

    LOGGER.info("Step 12: Pipeline completed successfully")
    print("\nPipeline completed successfully.")
    if mongo_db is None:
        print("MongoDB: unavailable - local QLF50 JSON fallback used.")
    else:
        print("MongoDB: document inserted and retrieved successfully.")
    print("Launch the dashboard with:")
    print("  py -m streamlit run teamx/dashboard.py")

    if mongo_client is not None:
        mongo_client.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Run Ireland COVID-19 analytics")
    parser.add_argument("--local", action="store_true", help="Use SQLite and local JSON without external databases")
    main(local=parser.parse_args().local)
