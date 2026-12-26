"""Regression checks against the supplied source snapshot."""
import json
import unittest
from tempfile import TemporaryDirectory
from unittest.mock import patch
from pathlib import Path
import pandas as pd
from sqlalchemy import create_engine
from teamx.ingestion import read_csv_sources, read_json_source
from teamx.preprocessing import preprocess_historical, preprocess_county, preprocess_employment
from teamx.storage import build_integrated_quarterly

ROOT = Path(__file__).resolve().parents[1]

class SourceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        h, c = read_csv_sources()
        cls.h, _ = preprocess_historical(h)
        cls.c, _ = preprocess_county(c)
        cls.e, _ = preprocess_employment(read_json_source())

    def test_historical_counts_and_dates(self):
        self.assertEqual(len(self.h), 2067)
        self.assertEqual(self.h["extract"].isna().sum(), 0)
        self.assertEqual(self.h["ndischcovidconf"].isna().sum(), 11)
        self.assertTrue(self.h["objectid"].is_unique)

    def test_counties(self):
        self.assertEqual(len(self.c), 35204)
        self.assertEqual(self.c["countyname"].nunique(), 26)
        self.assertFalse(self.c.duplicated(["countyname", "date_time_stamp"]).any())
        self.assertEqual(self.c["populationproportioncovidcases"].isna().sum(), 52)
        latest = self.c.sort_values("date_time_stamp").groupby("countyname").tail(1)
        self.assertEqual(latest.loc[latest["countyname"] == "Dublin", "confirmed_covid_19_cases_cumulative"].iloc[0], 512494)

    def test_cube(self):
        self.assertEqual(len(self.e), 6138)
        self.assertEqual(self.e["employment_rate"].isna().sum(), 2041)
        self.assertFalse(self.e.duplicated(["quarter", "sex", "education", "age_group"]).any())
        self.assertTrue(self.e["employment_rate"].dropna().between(0, 100).all())

    def test_integration(self):
        engine = create_engine("sqlite:///:memory:")
        with TemporaryDirectory() as output:
            with patch("teamx.storage.OUTPUT_DIR", Path(output)):
                integrated = build_integrated_quarterly(engine, self.h, self.c, self.e)
        engine.dispose()
        self.assertEqual(len(integrated), 31)
        self.assertTrue(integrated["quarter"].is_unique)
        rates = integrated.set_index("quarter")["employment_rate_all"]
        self.assertAlmostEqual(rates["2020Q2"], 68.8)
        self.assertAlmostEqual(rates["2026Q3"], 80.9)
        self.assertTrue(pd.isna(integrated.set_index("quarter").loc["2019Q1", "ncovidconf_mean"]))

class DashboardTests(unittest.TestCase):
    def test_all_pages(self):
        from streamlit.testing.v1 import AppTest
        app = AppTest.from_file(str(ROOT / "teamx/dashboard.py"), default_timeout=60).run()
        self.assertFalse(app.exception, str(app.exception))
        self.assertFalse(app.error, str(app.error))
        for page in app.sidebar.radio[0].options:
            app.sidebar.radio[0].set_value(page).run()
            self.assertFalse(app.exception, f"{page}: {app.exception}")
            self.assertFalse(app.error, f"{page}: {app.error}")

if __name__ == "__main__":
    unittest.main()
