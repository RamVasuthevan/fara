# /// script
# requires-python = ">=3.14"
# dependencies = ["duckdb"]
# ///

import csv
from dataclasses import dataclass, astuple
from datetime import date, datetime
from pathlib import Path

import duckdb

DATE_FMT = "%m/%d/%Y"


def parse_date(value: str) -> date | None:
    value = value.strip()
    if not value:
        return None
    return datetime.strptime(value, DATE_FMT).date()


def parse_int(value: str) -> int:
    return int(value.strip())


@dataclass
class Registrant:
    registration_number: int
    registration_date: date
    termination_date: date | None
    registrant_name: str
    business_name: str | None
    address_1: str | None
    address_2: str | None
    city: str | None
    state: str | None
    zip: str | None

    @staticmethod
    def from_row(row: list[str]) -> "Registrant":
        return Registrant(
            registration_number=parse_int(row[0]),
            registration_date=parse_date(row[1]),
            termination_date=parse_date(row[2]),
            registrant_name=row[3].strip(),
            business_name=row[4].strip() or None,
            address_1=row[5].strip() or None,
            address_2=row[6].strip() or None,
            city=row[7].strip() or None,
            state=row[8].strip() or None,
            zip=row[9].strip() or None,
        )


@dataclass
class RegistrantDoc:
    date_stamped: date | None
    registrant_name: str
    registration_number: int
    document_type: str | None
    short_form_name: str | None
    foreign_principal_name: str | None
    foreign_principal_country: str | None
    url: str | None

    @staticmethod
    def from_row(row: list[str]) -> "RegistrantDoc":
        return RegistrantDoc(
            date_stamped=parse_date(row[0]),
            registrant_name=row[1].strip(),
            registration_number=parse_int(row[2]),
            document_type=row[3].strip() or None,
            short_form_name=row[4].strip() or None,
            foreign_principal_name=row[5].strip() or None,
            foreign_principal_country=row[6].strip() or None,
            url=row[7].strip() or None,
        )


@dataclass
class ShortForm:
    short_form_termination_date: date | None
    short_form_date: date | None
    short_form_last_name: str | None
    short_form_first_name: str | None
    registration_number: int
    registration_date: date | None
    registrant_name: str
    address_1: str | None
    address_2: str | None
    city: str | None
    state: str | None
    zip: str | None

    @staticmethod
    def from_row(row: list[str]) -> "ShortForm":
        return ShortForm(
            short_form_termination_date=parse_date(row[0]),
            short_form_date=parse_date(row[1]),
            short_form_last_name=row[2].strip() or None,
            short_form_first_name=row[3].strip() or None,
            registration_number=parse_int(row[4]),
            registration_date=parse_date(row[5]),
            registrant_name=row[6].strip(),
            address_1=row[7].strip() or None,
            address_2=row[8].strip() or None,
            city=row[9].strip() or None,
            state=row[10].strip() or None,
            zip=row[11].strip() or None,
        )


@dataclass
class ForeignPrincipal:
    foreign_principal_termination_date: date | None
    foreign_principal: str
    foreign_principal_registration_date: date | None
    country_location_represented: str | None
    registration_number: int
    registrant_date: date | None
    registrant_name: str
    address_1: str | None
    address_2: str | None
    city: str | None
    state: str | None
    zip: str | None

    @staticmethod
    def from_row(row: list[str]) -> "ForeignPrincipal":
        return ForeignPrincipal(
            foreign_principal_termination_date=parse_date(row[0]),
            foreign_principal=row[1].strip(),
            foreign_principal_registration_date=parse_date(row[2]),
            country_location_represented=row[3].strip() or None,
            registration_number=parse_int(row[4]),
            registrant_date=parse_date(row[5]),
            registrant_name=row[6].strip(),
            address_1=row[7].strip() or None,
            address_2=row[8].strip() or None,
            city=row[9].strip() or None,
            state=row[10].strip() or None,
            zip=row[11].strip() or None,
        )


def parse_csv[T](csv_path: Path, row_class: type[T], expected_cols: int) -> tuple[list[T], list[tuple[int, list[str]]]]:
    """Parse a CSV file into a list of dataclass instances.

    Returns (parsed_rows, bad_rows) where bad_rows is a list of (line_number, raw_row).
    """
    parsed = []
    bad = []
    with open(csv_path, encoding="utf-8") as f:
        reader = csv.reader(f)
        next(reader)  # skip header
        for i, row in enumerate(reader, 2):
            if len(row) != expected_cols:
                bad.append((i, row))
                continue
            try:
                parsed.append(row_class.from_row(row))
            except (ValueError, IndexError):
                bad.append((i, row))
    return parsed, bad


def load_registrant(con: duckdb.DuckDBPyConnection, csv_path: Path) -> list[tuple[int, list[str]]]:
    rows, bad = parse_csv(csv_path, Registrant, expected_cols=10)
    con.execute("""
        create or replace table registrant (
            registration_number INTEGER,
            registration_date DATE,
            termination_date DATE,
            registrant_name VARCHAR,
            business_name VARCHAR,
            address_1 VARCHAR,
            address_2 VARCHAR,
            city VARCHAR,
            state VARCHAR,
            zip VARCHAR
        )
    """)
    con.executemany("insert into registrant values (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)", [astuple(r) for r in rows])
    return bad


def load_registrant_doc(con: duckdb.DuckDBPyConnection, csv_path: Path) -> list[tuple[int, list[str]]]:
    rows, bad = parse_csv(csv_path, RegistrantDoc, expected_cols=8)
    con.execute("""
        create or replace table registrant_doc (
            date_stamped DATE,
            registrant_name VARCHAR,
            registration_number INTEGER,
            document_type VARCHAR,
            short_form_name VARCHAR,
            foreign_principal_name VARCHAR,
            foreign_principal_country VARCHAR,
            url VARCHAR
        )
    """)
    con.executemany("insert into registrant_doc values (?, ?, ?, ?, ?, ?, ?, ?)", [astuple(r) for r in rows])
    return bad


def load_short_form(con: duckdb.DuckDBPyConnection, csv_path: Path) -> list[tuple[int, list[str]]]:
    rows, bad = parse_csv(csv_path, ShortForm, expected_cols=12)
    con.execute("""
        create or replace table short_form (
            short_form_termination_date DATE,
            short_form_date DATE,
            short_form_last_name VARCHAR,
            short_form_first_name VARCHAR,
            registration_number INTEGER,
            registration_date DATE,
            registrant_name VARCHAR,
            address_1 VARCHAR,
            address_2 VARCHAR,
            city VARCHAR,
            state VARCHAR,
            zip VARCHAR
        )
    """)
    con.executemany("insert into short_form values (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)", [astuple(r) for r in rows])
    return bad


def load_foreign_principal(con: duckdb.DuckDBPyConnection, csv_path: Path) -> list[tuple[int, list[str]]]:
    rows, bad = parse_csv(csv_path, ForeignPrincipal, expected_cols=12)
    con.execute("""
        create or replace table foreign_principal (
            foreign_principal_termination_date DATE,
            foreign_principal VARCHAR,
            foreign_principal_registration_date DATE,
            country_location_represented VARCHAR,
            registration_number INTEGER,
            registrant_date DATE,
            registrant_name VARCHAR,
            address_1 VARCHAR,
            address_2 VARCHAR,
            city VARCHAR,
            state VARCHAR,
            zip VARCHAR
        )
    """)
    con.executemany("insert into foreign_principal values (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)", [astuple(r) for r in rows])
    return bad


LOADERS = {
    "FARA_All_Registrants": load_registrant,
    "FARA_All_RegistrantDocs": load_registrant_doc,
    "FARA_All_ShortForms": load_short_form,
    "FARA_All_ForeignPrincipals": load_foreign_principal,
}


def load_all(data_dir: Path, db_path: Path) -> None:
    con = duckdb.connect(str(db_path))
    for dataset, loader in LOADERS.items():
        csv_path = (data_dir / f"{dataset}.csv").resolve()
        bad = loader(con, csv_path)
        if bad:
            print(f"{dataset}: {len(bad)} bad rows skipped")
            for line_num, row in bad[:3]:
                print(f"  line {line_num}: {row[:3]}...")
    con.close()


if __name__ == '__main__':
    script_dir = Path(__file__).parent
    data_dir = script_dir / "data"
    db_path = script_dir / "fara.duckdb"
    load_all(data_dir, db_path)
