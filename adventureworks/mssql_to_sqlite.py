#!/usr/bin/env python3
"""Copy AdventureWorks LT from SQL Server to SQLite, including SalesLT schema."""
import decimal
import os
import sqlite3
import urllib.parse
import uuid

from sqlalchemy import create_engine, inspect, text

# SQL Server connection (password from env or default)
SA_PASSWORD = os.environ.get("MSSQL_PASSWORD", "YourStrong@Passw0rd")
SA_PASSWORD_ENC = urllib.parse.quote(SA_PASSWORD, safe="")
MSSQL_URL = f"mssql+pymssql://sa:{SA_PASSWORD_ENC}@localhost:1433/AdventureWorksLT2019"
OUTPUT_DB = os.environ.get("OUTPUT_DB", "AdventureWorksLT2019.db")

# Tables to copy: (schema, table_name)
TABLES = [
    ("dbo", "BuildVersion"),
    ("dbo", "ErrorLog"),
    ("SalesLT", "Address"),
    ("SalesLT", "Customer"),
    ("SalesLT", "CustomerAddress"),
    ("SalesLT", "Product"),
    ("SalesLT", "ProductCategory"),
    ("SalesLT", "ProductDescription"),
    ("SalesLT", "ProductModel"),
    ("SalesLT", "ProductModelProductDescription"),
    ("SalesLT", "SalesOrderDetail"),
    ("SalesLT", "SalesOrderHeader"),
]


def main():
    engine = create_engine(MSSQL_URL)
    conn = engine.connect()
    inspector = inspect(engine)

    sqlite_conn = sqlite3.connect(OUTPUT_DB)

    for schema, table_name in TABLES:
        full_name = f"{schema}.{table_name}"
        sqlite_table = f"{schema}_{table_name}" if schema != "dbo" else table_name
        print(f"Copying {full_name} -> {sqlite_table}")

        try:
            pks = inspector.get_pk_constraint(table_name, schema=schema)
            pk_cols = pks.get("constrained_columns") or []
            pk = pk_cols[0] if len(pk_cols) == 1 else None
        except Exception:
            pk = None

        result = conn.execute(text(f'SELECT * FROM [{schema}].[{table_name}]'))
        rows = result.fetchall()
        columns = result.keys()

        if not rows:
            sqlite_conn.execute(
                f'CREATE TABLE IF NOT EXISTS "{sqlite_table}" ('
                + ", ".join(f'"{c}"' for c in columns)
                + ")"
            )
            sqlite_conn.commit()
            continue

        placeholders = ", ".join("?" for _ in columns)
        col_list = ", ".join(f'"{c}"' for c in columns)
        sqlite_conn.execute(f'DROP TABLE IF EXISTS "{sqlite_table}"')
        sqlite_conn.execute(
            f'CREATE TABLE "{sqlite_table}" ({col_list})'
        )
        def to_sqlite_val(v):
            if v is None:
                return None
            if isinstance(v, uuid.UUID):
                return str(v)
            if isinstance(v, decimal.Decimal):
                return float(v)
            if hasattr(v, "isoformat"):  # datetime, date
                return v.isoformat()
            return v

        for row in rows:
            sqlite_conn.execute(
                f'INSERT INTO "{sqlite_table}" ({col_list}) VALUES ({placeholders})',
                tuple(to_sqlite_val(x) for x in row),
            )
        sqlite_conn.commit()
        print(f"  -> {len(rows)} rows")

    conn.close()
    sqlite_conn.close()
    print(f"\nDone. Output: {OUTPUT_DB}")


if __name__ == "__main__":
    main()
