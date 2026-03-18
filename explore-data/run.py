# /// script
# requires-python = ">=3.14"
# dependencies = ["duckdb", "requests"]
# ///

from pathlib import Path

from download import download_file, unzip_file
from clean import clean_file, load_bad_row_fixes
from load import load_all

DATASETS: dict[str, dict] = {
    "FARA_All_Registrants": {"dedup_registrants": True},
    "FARA_All_RegistrantDocs": {},
    "FARA_All_ShortForms": {},
    "FARA_All_ForeignPrincipals": {"fixes_file": "foreign_principal_fixes.csv"},
}

script_dir = Path(__file__).parent
data_dir = script_dir / "data"
db_path = script_dir / "fara.duckdb"

data_dir.mkdir(exist_ok=True)

for dataset, config in DATASETS.items():
    zip_path = download_file(dataset, data_dir)
    csv_path = unzip_file(zip_path, data_dir)
    fixes = load_bad_row_fixes(script_dir / config["fixes_file"]) if "fixes_file" in config else None
    clean_file(csv_path, fixes=fixes, dedup_registrants=config.get("dedup_registrants", False))

load_all(data_dir, db_path)
