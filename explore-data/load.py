from pathlib import Path

import duckdb


def _read_csv(csv_path: Path) -> str:
    return f"read_csv('{csv_path}', all_varchar=true, normalize_names=true)"


def load_registrant(con: duckdb.DuckDBPyConnection, csv_path: Path) -> None:
    con.execute("drop table if exists registrant")
    con.execute("""
        create table registrant (
            registration_number INTEGER PRIMARY KEY,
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
    con.execute(f"""
        insert into registrant
        select
            registration_number::INTEGER,
            strptime(nullif(registration_date, ''), '%m/%d/%Y')::DATE,
            strptime(nullif(termination_date, ''), '%m/%d/%Y')::DATE,
            _name, -- normalize_names renames "Name" to "_name" (reserved word)
            business_name,
            trim(address_1),
            trim(address_2),
            trim(city),
            state,
            trim(zip)
        from {_read_csv(csv_path)}
    """)


def load_registrant_doc(con: duckdb.DuckDBPyConnection, csv_path: Path) -> None:
    con.execute("drop table if exists registrant_doc")
    con.execute("""
        create table registrant_doc (
            date_stamped DATE,
            registrant_name VARCHAR,
            registration_number INTEGER REFERENCES registrant(registration_number),
            document_type VARCHAR,
            short_form_name VARCHAR,
            foreign_principal_name VARCHAR,
            foreign_principal_country VARCHAR,
            url VARCHAR
        )
    """)
    con.execute(f"""
        insert into registrant_doc
        select
            strptime(nullif(date_stamped, ''), '%m/%d/%Y')::DATE,
            registrant_name,
            registration_number::INTEGER,
            document_type,
            short_form_name,
            foreign_principal_name,
            foreign_principal_country,
            url
        from {_read_csv(csv_path)}
    """)


def load_short_form(con: duckdb.DuckDBPyConnection, csv_path: Path) -> None:
    con.execute("drop table if exists short_form")
    con.execute("""
        create table short_form (
            short_form_termination_date DATE,
            short_form_date DATE,
            short_form_last_name VARCHAR,
            short_form_first_name VARCHAR,
            registration_number INTEGER REFERENCES registrant(registration_number),
            registration_date DATE,
            registrant_name VARCHAR,
            address_1 VARCHAR,
            address_2 VARCHAR,
            city VARCHAR,
            state VARCHAR,
            zip VARCHAR
        )
    """)
    con.execute(f"""
        insert into short_form
        select
            strptime(nullif(short_form_termination_date, ''), '%m/%d/%Y')::DATE,
            strptime(nullif(short_form_date, ''), '%m/%d/%Y')::DATE,
            short_form_last_name,
            short_form_first_name,
            registration_number::INTEGER,
            strptime(nullif(registration_date, ''), '%m/%d/%Y')::DATE,
            registrant_name,
            trim(address_1),
            trim(address_2),
            trim(city),
            state,
            trim(zip)
        from {_read_csv(csv_path)}
    """)


def load_foreign_principal(con: duckdb.DuckDBPyConnection, csv_path: Path) -> None:
    con.execute("drop table if exists foreign_principal")
    con.execute("""
        create table foreign_principal (
            foreign_principal_termination_date DATE,
            foreign_principal VARCHAR,
            foreign_principal_registration_date DATE,
            countrylocation_represented VARCHAR,
            registration_number INTEGER REFERENCES registrant(registration_number),
            registrant_date DATE,
            registrant_name VARCHAR,
            address_1 VARCHAR,
            address_2 VARCHAR,
            city VARCHAR,
            state VARCHAR,
            zip VARCHAR
        )
    """)
    con.execute(f"""
        insert into foreign_principal
        select
            strptime(nullif(foreign_principal_termination_date, ''), '%m/%d/%Y')::DATE,
            foreign_principal,
            strptime(nullif(foreign_principal_registration_date, ''), '%m/%d/%Y')::DATE,
            countrylocation_represented,
            registration_number::INTEGER,
            strptime(nullif(registrant_date, ''), '%m/%d/%Y')::DATE,
            registrant_name,
            trim(address_1),
            trim(address_2),
            trim(city),
            state,
            trim(zip)
        from {_read_csv(csv_path)}
    """)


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
        loader(con, csv_path)
    con.close()
