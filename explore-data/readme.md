# explore-data

## Encoding issues with DuckDB

I would like to do this all in DuckDB with [zipfs](https://duckdb.org/docs/extensions/zipfs) and [encoding](https://duckdb.org/docs/extensions/encoding) extensions.

The [FARA bulk data page](https://efile.fara.gov/ords/fara/f?p=API:BULKDATA) says that the files are encoded as `iso-8859-1` (or `ansi` for Windows users).

`latin-1`, `iso-8859-1`, and `ansi` are often used interchangeably, but they differ in the 0x80-0x9F range. ISO-8859-1 leaves those bytes undefined, while Windows-1252 (what Microsoft calls "ANSI") maps them to characters like curly quotes and em dashes. In practice, files labeled "iso-8859-1" or "ansi" are almost always Windows-1252. 

- **`latin-1`**: Fails because the files contain bytes in the 0x80-0x9F range (e.g. `0x92` — right single quote in "Land O' Lakes"), which are valid Windows-1252 but not valid ISO-8859-1.
- **`windows-1252-2000`** (via the [encodings extension](https://duckdb.org/docs/stable/core_extensions/encodings)): Has a [known bug](https://github.com/duckdb/duckdb-encodings/issues/10) that converts ASCII characters to fullwidth Unicode (e.g. `A` → `Ａ`), making the output unusable. See the [discussion](https://github.com/duckdb/duckdb/discussions/16379) and [Mytherin's response](https://github.com/duckdb/duckdb/discussions/16379#discussioncomment-14184072). A [fix](https://github.com/duckdb/duckdb-encodings/pull/13) is in progress.
