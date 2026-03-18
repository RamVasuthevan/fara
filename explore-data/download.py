import time
import random
import zipfile
from pathlib import Path

import requests


def get_download_url(dataset: str) -> str:
    BASE_URL = f"https://efile.fara.gov/bulk/zip/{dataset}.csv.zip"
    cache_busting_key = time.time() * 1000 + random.random() # Duplicate cache busting from webpage
    return f"{BASE_URL}?{cache_busting_key}"


def download_file(dataset: str, output_dir: Path) -> Path:
    url = get_download_url(dataset)
    dest = output_dir / f"{dataset}.csv.zip"
    resp = requests.get(url)
    resp.raise_for_status()
    dest.write_bytes(resp.content)
    return dest


def unzip_file(zip_path: Path, output_dir: Path) -> Path:
    with zipfile.ZipFile(zip_path) as zf:
        names = zf.namelist()
        assert len(names) == 1, f"Expected 1 file in zip, got {len(names)}: {names}"
        zf.extract(names[0], output_dir)
        return output_dir / names[0]
