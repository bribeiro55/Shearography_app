"""Read-only access to BD MCAT (SQL Server).

This is the ONLY file in the app that builds a SQL Server connection
string or writes SQL (NF1). It exposes a single operation: given a
barcode, return the matching Article, or None if the barcode isn't in
the view.

Barcodes are confirmed unique in `mcat_TireObject_View13`, so this is a
single-row lookup rather than a "pick the most recent" problem.
"""

from __future__ import annotations

from typing import Optional

import pyodbc

from app.config import MCATConfig

# Placeholder driver name. Whether this should be "ODBC Driver 17 for SQL
# Server" (via msodbcsql17) or a FreeTDS-based driver depends on whether
# MCAT auth is Kerberos or NTLM (see Open Questions #1 in the brief).
_ODBC_DRIVER = "{ODBC Driver 17 for SQL Server}"

_SELECT_ARTICLE_SQL = """
    SELECT TOP 1 PlannedArticle10
    FROM {view}
    WHERE barcode = ?
"""


def _build_connection_string(config: MCATConfig) -> str:
    return (
        f"DRIVER={_ODBC_DRIVER};"
        f"SERVER={config.server};"
        f"DATABASE={config.database};"
        f"UID={config.username};"
        f"PWD={config.password};"
    )


def get_article_for_barcode(config: MCATConfig, barcode: str) -> Optional[str]:
    """Look up the Article for a given barcode in BD MCAT.

    Returns the Article string, or None if the barcode has no matching
    row in the view. Never writes to MCAT.
    """
    conn_str = _build_connection_string(config)
    query = _SELECT_ARTICLE_SQL.format(view=config.view)

    with pyodbc.connect(conn_str, timeout=5) as conn:
        cursor = conn.cursor()
        cursor.execute(query, barcode)
        row = cursor.fetchone()

    if row is None:
        return None
    return row[0]
