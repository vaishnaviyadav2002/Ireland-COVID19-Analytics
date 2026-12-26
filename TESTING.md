# Verification
This portfolio-ready revision preserves the original Group 11 coursework's data and architecture. The original source archive was not modified.

## Changes
- Explicit local execution mode and documented reproducible installation.
- Validated source timestamps, duplicate keys and null observations; kept missing values null.
- One-to-one quarterly integration using county-quarter endpoint snapshots.
- Atomic writes for raw and processed SQL tables; removed redundant SQL drop/recreate operations.
- Corrected county snapshot end-of-day selection, chart labeling, chart comparison and filter handling.
- Added regression checks for all three data sources, integrated quarter values, and all dashboard sections.
- Excluded local database, secrets, environment and cache files from Git.

## Run
```bash
python -m teamx.run_pipeline --local
# Set TEAMX_LOCAL=1 in your shell:
python -m unittest discover -s tests -v
```

Local execution uses SQLite and the supplied QLF50 JSON. Live PostgreSQL and MongoDB integrations require configured servers; local tests alone do not verify those services.

## Verified results (26 December 2026)
- Full pipeline completed, regenerating the SQLite database from the original CSV and JSON files.
- 2,067 historical observations, 35,204 county observations (26 counties), and 6,138 JSON-Stat cells.
- 31 integrated quarterly rows; no duplicate quarter keys.
- 12 PNG charts generated.
- 5/5 automated tests passed, including loading all five Streamlit sections without errors.
- Pearson r = -0.610 across 24 complete quarterly pairs (descriptive, not causal).
