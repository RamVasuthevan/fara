# /// script
# requires-python = ">=3.14"
# dependencies = ["requests"]
# ///

import csv
import io
import time
import random
import zipfile
from pathlib import Path

import requests

DATASETS = [
    "FARA_All_Registrants",
    "FARA_All_RegistrantDocs",
    "FARA_All_ShortForms",
    "FARA_All_ForeignPrincipals",
]

def get_download_url(dataset: str) -> str:
    BASE_URL = f"https://efile.fara.gov/bulk/zip/{dataset}.csv.zip"
    cache_busting_key = time.time() * 1000 + random.random() # Duplicate cache busting from webpage
    return f"{BASE_URL}?{cache_busting_key}"

def rewrite_csv(text: str) -> str:
    """Re-parse and re-write CSV to fix multiline fields and quoting issues.

    Python's csv module handles multiline quoted fields and most quoting edge
    cases better than DuckDB's parser. Re-writing normalizes the output so
    DuckDB can load it with default settings. 15 rows in foreign_principals
    have unfixable quoting (e.g. unescaped quotes inside parens like ("SAR"))
    and will have shifted columns.
    """
    reader = csv.reader(io.StringIO(text))
    output = io.StringIO()
    writer = csv.writer(output, quoting=csv.QUOTE_ALL)
    for row in reader:
        # Strip internal newlines from fields — they're artifacts of the FARA exporter
        row = [field.replace('\r', ' ').replace('\n', ' ') for field in row]
        writer.writerow(row)
    return output.getvalue()

def download_all_files(output_dir: Path) -> None:
    output_dir.mkdir(exist_ok=True)
    for dataset in DATASETS:
        url = get_download_url(dataset)
        dest = output_dir / f"{dataset}.csv.zip"
        resp = requests.get(url)
        resp.raise_for_status()
        dest.write_bytes(resp.content)

def unzip_all_files(data_dir: Path) -> None:
    for zip_path in data_dir.glob("*.csv.zip"):
        with zipfile.ZipFile(zip_path) as zf:
            for name in zf.namelist():
                data = zf.read(name)
                text = data.decode('windows-1252') # DuckDB's windows-1252 encoding support is broken, see readme.md
                text = rewrite_csv(text)
                (data_dir / name).write_text(text, encoding='utf-8')

if __name__ == '__main__':
    script_dir = Path(__file__).parent
    data_dir = script_dir / "data"
    download_all_files(data_dir)
    unzip_all_files(data_dir)
