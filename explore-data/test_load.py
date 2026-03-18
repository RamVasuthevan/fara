# /// script
# requires-python = ">=3.14"
# dependencies = ["duckdb", "pytest"]
# ///

import csv
import io
from pathlib import Path

import duckdb
import pytest

from clean import join_multiline_fields, fix_bad_rows
from load import (
    load_registrant,
    load_registrant_doc,
    load_short_form,
    load_foreign_principal,
)


@pytest.fixture
def con():
    c = duckdb.connect(":memory:")
    yield c
    c.close()


def _write_csv(tmp_path: Path, name: str, content: str) -> Path:
    p = tmp_path / name
    p.write_text(content, encoding="utf-8")
    return p


REGISTRANT_CSV = (
    '"Registration Number","Registration Date","Termination Date","Name","Business Name",'
    '"Address 1","Address 2","City","State","Zip"\r\n'
    '"7704","03/16/2026","","Keybridge Communications","","1722A Wisconsin Avenue, NW",""," Washington","DC"," 20007 "\r\n'
    '"3133","08/05/1980","02/05/1991","David Apter","","1706 R Street, N.W.","","Washington","DC","20009"\r\n'
    '"4797","04/20/1993","05/06/1993","Test Registrant","","Khartoum","","","",""\r\n'
)


class TestLoadRegistrant:
    def test_row_count(self, con, tmp_path):
        csv_path = _write_csv(tmp_path, "r.csv", REGISTRANT_CSV)
        load_registrant(con, csv_path)
        assert con.execute("select count(*) from registrant").fetchone()[0] == 3

    def test_types(self, con, tmp_path):
        csv_path = _write_csv(tmp_path, "r.csv", REGISTRANT_CSV)
        load_registrant(con, csv_path)
        cols = {r[0]: r[1] for r in con.execute("describe registrant").fetchall()}
        assert cols["registration_number"] == "INTEGER"
        assert cols["registration_date"] == "DATE"
        assert cols["termination_date"] == "DATE"
        assert cols["registrant_name"] == "VARCHAR"

    def test_date_parsing(self, con, tmp_path):
        csv_path = _write_csv(tmp_path, "r.csv", REGISTRANT_CSV)
        load_registrant(con, csv_path)
        row = con.execute("select registration_date from registrant where registration_number = 7704").fetchone()
        assert str(row[0]) == "2026-03-16"

    def test_null_termination_date(self, con, tmp_path):
        csv_path = _write_csv(tmp_path, "r.csv", REGISTRANT_CSV)
        load_registrant(con, csv_path)
        row = con.execute("select termination_date from registrant where registration_number = 7704").fetchone()
        assert row[0] is None

    def test_city_trimmed(self, con, tmp_path):
        csv_path = _write_csv(tmp_path, "r.csv", REGISTRANT_CSV)
        load_registrant(con, csv_path)
        row = con.execute("select city from registrant where registration_number = 7704").fetchone()
        assert row[0] == "Washington"

    def test_zip_trimmed(self, con, tmp_path):
        csv_path = _write_csv(tmp_path, "r.csv", REGISTRANT_CSV)
        load_registrant(con, csv_path)
        row = con.execute("select zip from registrant where registration_number = 7704").fetchone()
        assert row[0] == "20007"

    def test_registrant_name_column(self, con, tmp_path):
        csv_path = _write_csv(tmp_path, "r.csv", REGISTRANT_CSV)
        load_registrant(con, csv_path)
        cols = [r[0] for r in con.execute("describe registrant").fetchall()]
        assert "registrant_name" in cols
        assert "_name" not in cols


def _create_parent_registrant(con, tmp_path):
    """Create the registrant table so child tables can reference it."""
    csv_path = _write_csv(tmp_path, "r.csv", REGISTRANT_CSV)
    load_registrant(con, csv_path)


class TestLoadRegistrantDoc:
    CSV = (
        '"Date Stamped","Registrant Name","Registration Number","Document Type",'
        '"Short Form Name","Foreign Principal Name","Foreign Principal Country","URL"\r\n'
        '"01/15/2026","Test Corp","7704","Exhibit AB","","","FRANCE","https://example.com/doc.pdf"\r\n'
    )

    def test_row_count(self, con, tmp_path):
        _create_parent_registrant(con, tmp_path)
        csv_path = _write_csv(tmp_path, "rd.csv", self.CSV)
        load_registrant_doc(con, csv_path)
        assert con.execute("select count(*) from registrant_doc").fetchone()[0] == 1

    def test_types(self, con, tmp_path):
        _create_parent_registrant(con, tmp_path)
        csv_path = _write_csv(tmp_path, "rd.csv", self.CSV)
        load_registrant_doc(con, csv_path)
        cols = {r[0]: r[1] for r in con.execute("describe registrant_doc").fetchall()}
        assert cols["date_stamped"] == "DATE"
        assert cols["registration_number"] == "INTEGER"


class TestLoadShortForm:
    CSV = (
        '"Short Form Termination Date","Short Form Date","Short Form Last Name","Short Form First Name",'
        '"Registration Number","Registration Date","Registrant Name",'
        '"Address 1","Address 2","City","State","Zip"\r\n'
        '"01/01/2026","12/01/2025","Smith","John","7704","03/16/2026","Test Corp",'
        '"123 Main St",""," Arlington ","VA"," 22201"\r\n'
    )

    def test_row_count(self, con, tmp_path):
        _create_parent_registrant(con, tmp_path)
        csv_path = _write_csv(tmp_path, "sf.csv", self.CSV)
        load_short_form(con, csv_path)
        assert con.execute("select count(*) from short_form").fetchone()[0] == 1

    def test_city_trimmed(self, con, tmp_path):
        _create_parent_registrant(con, tmp_path)
        csv_path = _write_csv(tmp_path, "sf.csv", self.CSV)
        load_short_form(con, csv_path)
        row = con.execute("select city from short_form").fetchone()
        assert row[0] == "Arlington"


class TestLoadForeignPrincipal:
    CSV = (
        '"Foreign Principal Termination Date","Foreign Principal","Foreign Principal Registration Date",'
        '"Country/Location Represented","Registration Number","Registrant Date","Registrant Name",'
        '"Address 1","Address 2","City","State","Zip"\r\n'
        '"05/06/1993","National Petroleum Company","04/20/1993","SUDAN","4797","04/20/1993",'
        '"Test Registrant","Khartoum","","","",""\r\n'
    )

    def test_row_count(self, con, tmp_path):
        _create_parent_registrant(con, tmp_path)
        csv_path = _write_csv(tmp_path, "fp.csv", self.CSV)
        load_foreign_principal(con, csv_path)
        assert con.execute("select count(*) from foreign_principal").fetchone()[0] == 1

    def test_types(self, con, tmp_path):
        _create_parent_registrant(con, tmp_path)
        csv_path = _write_csv(tmp_path, "fp.csv", self.CSV)
        load_foreign_principal(con, csv_path)
        cols = {r[0]: r[1] for r in con.execute("describe foreign_principal").fetchall()}
        assert cols["foreign_principal_termination_date"] == "DATE"
        assert cols["registration_number"] == "INTEGER"


class TestJoinMultilineFields:
    def test_joins_continuation_lines(self):
        text = '"a","line1\nline2","c"\r\n'
        result = join_multiline_fields(text)
        assert "line1 line2" in result

    def test_preserves_normal_rows(self):
        text = '"a","b","c"\r\n"1","2","3"\r\n'
        result = join_multiline_fields(text)
        assert '"1"' in result
        assert '"3"' in result


class TestFixBadRows:
    def test_known_bad_row_replaced(self):
        text = '"C1","C2","C3"\r\n"a","b","c","extra"\r\n"1","2","3"\r\n'
        fixes = {"a|b|c|extra": ["a", "b and c", "d"]}
        result = fix_bad_rows(text, fixes)
        reader = csv.reader(io.StringIO(result))
        next(reader)
        row = next(reader)
        assert row == ["a", "b and c", "d"]

    def test_unknown_bad_row_raises(self):
        text = '"C1","C2","C3"\r\n"a","b","c","extra"\r\n'
        with pytest.raises(ValueError, match="Unknown bad row"):
            fix_bad_rows(text, {})


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
