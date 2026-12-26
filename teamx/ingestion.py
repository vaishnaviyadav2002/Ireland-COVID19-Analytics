import json
import logging
import os
import re
from pathlib import Path

import pandas as pd
from dotenv import load_dotenv
from pymongo import MongoClient
from sqlalchemy import create_engine, text
from sqlalchemy.engine import Engine

LOGGER = logging.getLogger(__name__)
PROJECT_ROOT = Path(__file__).resolve().parents[1]
RAW_DIR = PROJECT_ROOT / "data" / "raw"


def load_settings() -> dict:
    # Read local settings first. Use safe defaults for local use.
    load_dotenv(PROJECT_ROOT / ".env")
    return {
        "postgres_url": os.getenv(
            "POSTGRES_URL",
            "postgresql+psycopg://postgres:postgres"
            "@localhost:5432/covid_analytics",
        ),
        "mongo_url": os.getenv("MONGO_URL", "mongodb://localhost:27017"),
        "mongo_db": os.getenv("MONGO_DB", "covid_analytics"),
    }


def connect_postgres(settings: dict = None) -> Engine:
    settings = settings or load_settings()
    engine = create_engine(settings["postgres_url"], pool_pre_ping=True)
    try:
        with engine.connect() as connection:
            connection.execute(text("SELECT 1"))
    except Exception:
        engine.dispose()
        raise
    return engine


def connect_mongodb(settings: dict = None):
    settings = settings or load_settings()
    client = MongoClient(settings["mongo_url"], serverSelectionTimeoutMS=5000)
    try:
        client.admin.command("ping")
    except Exception:
        client.close()
        raise
    return client, client[settings["mongo_db"]]


def read_csv_sources() -> tuple[pd.DataFrame, pd.DataFrame]:
    # Both source files are stored in the project's raw data folder.
    historical = pd.read_csv(
        RAW_DIR / "COVID-19_NOCA_ICUBIS_Historic_Time_Series.csv",
        encoding="utf-8-sig",
    )
    county = pd.read_csv(
        RAW_DIR / "Covid19CountyStatisticsHPSCIreland.csv",
        encoding="utf-8-sig",
    )
    return historical, county


def read_json_source() -> dict:
    with open(RAW_DIR / "QLF50.json", "r", encoding="utf-8-sig") as handle:
        return json.load(handle)


def _standard_csv_names(frame: pd.DataFrame) -> pd.DataFrame:
    frame = frame.copy()
    frame.columns = [
        re.sub(r"[^a-z0-9]+", "_", str(column).strip().lower()).strip("_")
        for column in frame.columns
    ]
    return frame


def ingest_raw(
    engine: Engine, historical: pd.DataFrame, county: pd.DataFrame
) -> dict:
    historical_db = _standard_csv_names(historical)
    county_db = _standard_csv_names(county)

    # Use one transaction for both tables; a failed write cannot leave
    # one new dataset paired with an old one.
    with engine.begin() as connection:
        if engine.dialect.name == "sqlite":
            historical_db.to_sql("raw_historical_covid", connection, if_exists="replace", index=False)
            county_db.to_sql("raw_county_covid", connection, if_exists="replace", index=False)
        else:
            connection.execute(text("TRUNCATE TABLE raw_historical_covid, raw_county_covid"))
            historical_db.to_sql("raw_historical_covid", connection, if_exists="append", index=False, chunksize=1000)
            county_db.to_sql("raw_county_covid", connection, if_exists="append", index=False, chunksize=5000)

    return {
        "historical": len(historical_db),
        "county": len(county_db),
    }


def ingest_original_json(mongo_db, document: dict) -> int:
    collection = mongo_db["qlf50_original"]
    record = dict(document)
    record["_id"] = "QLF50"
    result = collection.replace_one({"_id": "QLF50"}, record, upsert=True)
    if not result.acknowledged:
        raise RuntimeError(
            "MongoDB did not acknowledge the QLF50 document insert"
        )
    count = collection.count_documents({"_id": "QLF50"})
    if count != 1:
        raise RuntimeError("MongoDB QLF50 document count is not 1")
    return count


def retrieve_raw(
    engine: Engine, mongo_db
) -> tuple[pd.DataFrame, pd.DataFrame, dict]:
    historical = pd.read_sql(
        "SELECT * FROM raw_historical_covid ORDER BY objectid", engine
    )
    county = pd.read_sql(
        "SELECT * FROM raw_county_covid ORDER BY objectid", engine
    )
    document = mongo_db["qlf50_original"].find_one({"_id": "QLF50"})
    if document is None:
        raise RuntimeError("QLF50 document was not found in MongoDB")
    document.pop("_id", None)
    return historical, county, document
