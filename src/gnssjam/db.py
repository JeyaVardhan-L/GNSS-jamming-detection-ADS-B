"""One place to open DuckDB, always in UTC.

DuckDB truncates and extracts from timestamps in the session time zone, which defaults to the computer's own.
On a machine set to IST, "one day" became two half-windows and results depended on where the code ran.
ADS-B days are UTC days, so every query in this project goes through connect().
"""

import duckdb


def connect() -> "duckdb.DuckDBPyConnection":
    con = duckdb.connect()
    con.execute("set TimeZone = 'UTC'")
    return con
