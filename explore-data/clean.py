import csv
import io
from pathlib import Path


def load_bad_row_fixes(fixes_path: Path) -> dict[str, list[str]]:
    """Load bad row fixes from CSV. Key is the broken row joined by |."""
    fixes = {}
    with open(fixes_path, encoding="utf-8") as f:
        reader = csv.reader(f)
        next(reader)  # skip header
        for row in reader:
            broken_row = row[0]
            fixed = row[1:]
            fixes[broken_row] = fixed
    return fixes


def join_multiline_fields(text: str) -> str:
    """Join continuation lines back onto their starting line.

    Some FARA CSV fields span multiple lines (e.g. registrant names).
    A continuation line is any line that doesn't start with a quote character.
    """
    fixed_lines: list[str] = []
    for line in text.splitlines():
        if not fixed_lines or line.startswith('"'):
            fixed_lines.append(line)
        else:
            fixed_lines[-1] += " " + line
    return "\r\n".join(fixed_lines) + "\r\n"


def fix_bad_rows(text: str, fixes: dict[str, list[str]]) -> str:
    """Replace known bad rows with corrected versions.

    Bad rows are identified by joining all their parsed fields with |
    and looking up in the fixes dict. Unknown bad rows raise an error.
    """
    reader = csv.reader(io.StringIO(text))
    header = next(reader)
    expected_cols = len(header)

    output = io.StringIO()
    writer = csv.writer(output, quoting=csv.QUOTE_ALL)
    writer.writerow(header)

    for row in reader:
        if len(row) != expected_cols:
            key = _row_key(row)
            if key not in fixes:
                raise ValueError(
                    f"Unknown bad row ({len(row)} cols, expected {expected_cols}): {row[:3]}..."
                )
            row = fixes[key]
        writer.writerow(row)

    return output.getvalue()


# Registration 5769 (O'Malley, Sheila) appears twice in the source data.
# The row terminated on the same day it was registered is the erroneous one.
KNOWN_DUPLICATE_ROWS = {
    "5769|09/19/2006|09/19/2006|O'Malley, Sheila||98 Herrick Road||Southhampton|NY|11968",
}


def _row_key(row: list[str]) -> str:
    """Join row fields with | to create a lookup key."""
    return "|".join(row)


def remove_duplicate_registrants(text: str) -> str:
    """Remove known duplicate registrant rows. Raises on unknown duplicates.

    Uses two data structures:
    - seen: maps registration_number -> last row seen, to detect duplicates
    - rows: ordered list of rows to keep in the output
    When a dup is found, we check if either the current or previous row is
    in KNOWN_DUPLICATE_ROWS and drop the known-bad one.
    """
    reader = csv.reader(io.StringIO(text))
    header = next(reader)

    seen: dict[str, list[str]] = {}
    rows: list[list[str]] = []

    for row in reader:
        reg_num = row[0]
        key = _row_key(row)
        if reg_num in seen:
            if key in KNOWN_DUPLICATE_ROWS:
                continue  # current row is the known-bad dup, skip it
            prev_key = _row_key(seen[reg_num])
            if prev_key in KNOWN_DUPLICATE_ROWS:
                # previous row was the known-bad dup, remove it
                rows = [r for r in rows if r[0] != reg_num]
            else:
                raise ValueError(
                    f"Unknown duplicate registration_number {reg_num}: {row[:3]}..."
                )
        seen[reg_num] = row
        rows.append(row)

    output = io.StringIO()
    writer = csv.writer(output, quoting=csv.QUOTE_ALL)
    writer.writerow(header)
    for row in rows:
        writer.writerow(row)
    return output.getvalue()


def normalize_csv(text: str) -> str:
    """Re-parse and re-write CSV through Python's csv module.

    This normalizes quoting so DuckDB can parse the output.
    Python's csv module handles edge cases (like ""Togo") that DuckDB can't.
    """
    reader = csv.reader(io.StringIO(text))
    output = io.StringIO()
    writer = csv.writer(output, quoting=csv.QUOTE_ALL)
    for row in reader:
        writer.writerow(row)
    return output.getvalue()


def clean_file(
    csv_path: Path,
    fixes: dict[str, list[str]] | None = None,
    dedup_registrants: bool = False,
) -> None:
    """Clean a single CSV file in place: fix encoding, multiline fields, bad rows, and quoting."""
    text = csv_path.read_bytes().decode('windows-1252') # DuckDB's windows-1252 encoding support is broken, see readme.md
    text = join_multiline_fields(text)
    if fixes:
        text = fix_bad_rows(text, fixes)
    if dedup_registrants:
        text = remove_duplicate_registrants(text)
    text = normalize_csv(text)
    csv_path.write_text(text, encoding='utf-8')
