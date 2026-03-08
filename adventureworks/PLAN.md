# AdventureWorks .bak → SQLite .db Conversion Plan

## Goal
Convert `AdventureWorksLT2019.bak` (SQL Server backup) to `AdventureWorksLT2019.db` (SQLite) for use with Moodle CodeRunner.

## Steps

1. **Restore .bak to SQL Server** (via Docker)
   - Run SQL Server 2019 in Docker
   - Copy .bak into container
   - RESTORE DATABASE

2. **Export to SQLite**
   - Use `mssql_to_sqlite.py` (custom script) to copy all tables including SalesLT schema
   - Requires: pymssql, sqlalchemy (installed in .venv)

## Prerequisites
- Docker
- Python 3 + pip
- `db-to-sqlite` and `pymssql` (or ODBC driver on Linux)

## Output
- `AdventureWorksLT2019.db` in the same directory

## Usage
```bash
./convert_bak_to_db.sh
```

## Note for Moodle CodeRunner
- SalesLT tables in SQLite are named `SalesLT_Address`, `SalesLT_Customer`, etc.
- Use these names in SQL questions: `SELECT * FROM SalesLT_Product;`

## Exports
- `AdventureWorksLT_schema.md` - Mermaid ER diagram + table summary
- `AdventureWorksLT_schema.mmd` - Standalone Mermaid diagram (for CLI export to PNG/SVG)

## Completed
- [x] Restore .bak via Docker SQL Server
- [x] Convert to SQLite with mssql_to_sqlite.py (all 12 tables including SalesLT)
- [x] Mermaid ER diagram
