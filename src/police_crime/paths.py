"""Location of the raw data files (never modified)."""

from pathlib import Path

# Project root: src/police_crime/paths.py -> three levels up
ROOT = Path(__file__).resolve().parents[2]
RAW_DATA = ROOT / "data" / "raw"

# Municipal police staffing: 12 yearly files (Ministry of the Interior)
POLICE_DIR = RAW_DATA / "municipal_police"

# Recorded crime by commune (SSMSI), June 2026 release, 2026 geography
CRIME_DIR = RAW_DATA / "crime"
CRIME_FILE = CRIME_DIR / "donnee-data.gouv-2025-geographie2026-produit-le2026-06-25.csv.gz"
COMMUNES_FILE = CRIME_DIR / "info-complements-data.gouv-2025-geographie2026-produit-le2026-06-25.xlsx"
