# /// script
# requires-python = ">=3.14"
# dependencies = ["duckdb", "pytest", "requests"]
# ///

from datetime import date
from pathlib import Path

import duckdb
import pytest

from download import rewrite_csv
from load import (
    Registrant,
    RegistrantDoc,
    ShortForm,
    ForeignPrincipal,
    parse_csv,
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
)


class TestRegistrantParsing:
    def test_from_row(self):
        row = ["7704", "03/16/2026", "", "Keybridge Communications", "", "1722A Wisconsin Avenue, NW", "", " Washington", "DC", " 20007 "]
        r = Registrant.from_row(row)
        assert r.registration_number == 7704
        assert r.registration_date == date(2026, 3, 16)
        assert r.termination_date is None
        assert r.registrant_name == "Keybridge Communications"
        assert r.city == "Washington"
        assert r.zip == "20007"

    def test_with_termination_date(self):
        row = ["3133", "08/05/1980", "02/05/1991", "David Apter", "", "1706 R Street", "", "Washington", "DC", "20009"]
        r = Registrant.from_row(row)
        assert r.termination_date == date(1991, 2, 5)


class TestRegistrantDocParsing:
    def test_from_row(self):
        row = ["01/15/2026", "Test Corp", "7704", "Exhibit AB", "", "", "FRANCE", "https://example.com/doc.pdf"]
        r = RegistrantDoc.from_row(row)
        assert r.date_stamped == date(2026, 1, 15)
        assert r.registration_number == 7704
        assert r.url == "https://example.com/doc.pdf"


class TestShortFormParsing:
    def test_from_row(self):
        row = ["01/01/2026", "12/01/2025", "Smith", "John", "7704", "03/16/2026", "Test Corp", "123 Main St", "", " Arlington ", "VA", " 22201"]
        s = ShortForm.from_row(row)
        assert s.short_form_last_name == "Smith"
        assert s.registration_number == 7704
        assert s.city == "Arlington"
        assert s.zip == "22201"


class TestForeignPrincipalParsing:
    def test_from_row(self):
        row = ["05/06/1993", "National Petroleum Company", "04/20/1993", "SUDAN", "4797", "04/20/1993", "Test Registrant", "Khartoum", "", "", "", ""]
        fp = ForeignPrincipal.from_row(row)
        assert fp.registration_number == 4797
        assert fp.foreign_principal == "National Petroleum Company"
        assert fp.country_location_represented == "SUDAN"


class TestParseCsv:
    def test_bad_rows_skipped(self, tmp_path):
        csv_content = (
            '"Col1","Col2"\r\n'
            '"a","b"\r\n'
            '"c","d","extra"\r\n'
            '"e","f"\r\n'
        )
        csv_path = _write_csv(tmp_path, "test.csv", csv_content)

        class FakeRow:
            @staticmethod
            def from_row(row):
                return row

        rows, bad = parse_csv(csv_path, FakeRow, expected_cols=2)
        assert len(rows) == 2
        assert len(bad) == 1
        assert bad[0][0] == 3  # line 3


class TestLoadRegistrant:
    def test_loads_into_duckdb(self, con, tmp_path):
        csv_path = _write_csv(tmp_path, "r.csv", REGISTRANT_CSV)
        bad = load_registrant(con, csv_path)
        assert bad == []
        assert con.execute("select count(*) from registrant").fetchone()[0] == 2

    def test_types(self, con, tmp_path):
        csv_path = _write_csv(tmp_path, "r.csv", REGISTRANT_CSV)
        load_registrant(con, csv_path)
        cols = {r[0]: r[1] for r in con.execute("describe registrant").fetchall()}
        assert cols["registration_number"] == "INTEGER"
        assert cols["registration_date"] == "DATE"
        assert cols["termination_date"] == "DATE"
        assert cols["registrant_name"] == "VARCHAR"

    def test_values(self, con, tmp_path):
        csv_path = _write_csv(tmp_path, "r.csv", REGISTRANT_CSV)
        load_registrant(con, csv_path)
        row = con.execute("select * from registrant where registration_number = 7704").fetchone()
        assert row[0] == 7704
        assert str(row[1]) == "2026-03-16"
        assert row[2] is None  # termination_date
        assert row[3] == "Keybridge Communications"
        assert row[7] == "Washington"  # trimmed
        assert row[9] == "20007"  # trimmed


class TestLoadForeignPrincipal:
    CSV = (
        '"Foreign Principal Termination Date","Foreign Principal","Foreign Principal Registration Date",'
        '"Country/Location Represented","Registration Number","Registrant Date","Registrant Name",'
        '"Address 1","Address 2","City","State","Zip"\r\n'
        '"05/06/1993","National Petroleum Company","04/20/1993","SUDAN","4797","04/20/1993",'
        '"Test Registrant","Khartoum","","","",""\r\n'
    )

    def test_loads(self, con, tmp_path):
        csv_path = _write_csv(tmp_path, "fp.csv", self.CSV)
        bad = load_foreign_principal(con, csv_path)
        assert bad == []
        assert con.execute("select count(*) from foreign_principal").fetchone()[0] == 1

    def test_bad_rows_reported(self, con, tmp_path):
        bad_csv = self.CSV + '"bad","row","with","wrong","col","count"\r\n'
        csv_path = _write_csv(tmp_path, "fp.csv", bad_csv)
        bad = load_foreign_principal(con, csv_path)
        assert len(bad) == 1


class TestRewriteCsv:
    def test_multiline_field_flattened(self):
        text = '"a","b\nc","d"\r\n'
        result = rewrite_csv(text)
        assert "\n" not in result.split("\r\n")[0].replace('"', "")

    def test_preserves_normal_rows(self):
        text = '"a","b","c"\r\n"1","2","3"\r\n'
        result = rewrite_csv(text)
        assert '"1"' in result
        assert '"2"' in result
        assert '"3"' in result


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
