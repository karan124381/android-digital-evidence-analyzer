from __future__ import annotations

import re
import sqlite3
from contextlib import closing
from pathlib import Path

import pandas as pd


SUSPICIOUS_KEYWORDS = ("password", "bank", "transfer", "crypto", "weapon", "delete", "hide")
DATABASE_EXTENSIONS = {".db", ".sqlite", ".sqlite3"}
TABLE_ALIASES = {
    "messages": ("sms", "messages", "sms_messages"),
    "call_logs": ("call_logs", "calls", "phone_calls"),
    "contacts": ("contacts", "people", "address_book"),
    "app_activity": ("app_activity", "application_activity", "app_usage", "app_events", "app_data", "application_data", "installed_apps"),
    "device_system_logs": ("device_system_logs", "system_logs", "system_events", "device_logs", "event_logs"),
    "staging": ("staged_files", "staging", "file_activity", "file_events", "downloads"),
}


def _table_names(connection: sqlite3.Connection) -> list[str]:
    return [
        row[0]
        for row in connection.execute(
            "SELECT name FROM sqlite_master WHERE type = 'table' AND name NOT LIKE 'sqlite_%'"
        )
    ]


def _read_matching_table(
    connection: sqlite3.Connection, names: list[str], aliases: tuple[str, ...]
) -> pd.DataFrame:
    by_lower = {name.lower(): name for name in names}
    table = next((by_lower[name] for name in aliases if name in by_lower), None)
    if not table:
        return pd.DataFrame()
    escaped = table.replace('"', '""')
    return pd.read_sql_query(f'SELECT * FROM "{escaped}"', connection)


def _combine_frames(current: pd.DataFrame, incoming: pd.DataFrame) -> pd.DataFrame:
    if incoming.empty:
        return current
    return pd.concat([current, incoming], ignore_index=True, sort=False) if not current.empty else incoming


def analyze_database(evidence_root: Path) -> dict[str, pd.DataFrame]:
    output = {category: pd.DataFrame() for category in TABLE_ALIASES}
    databases = sorted(
        path for path in evidence_root.rglob("*")
        if path.is_file() and path.suffix.lower() in DATABASE_EXTENSIONS
    )
    for database in databases:
        try:
            uri = database.resolve().as_uri() + "?mode=ro"
            with closing(sqlite3.connect(uri, uri=True)) as connection:
                names = _table_names(connection)
                for category, aliases in TABLE_ALIASES.items():
                    output[category] = _combine_frames(
                        output[category], _read_matching_table(connection, names, aliases)
                    )
        except sqlite3.Error as exc:
            raise RuntimeError(f"Could not read SQLite database '{database.name}': {exc}") from exc

    text_columns = [
        column for column in output["messages"].columns
        if any(term in column.lower() for term in ("body", "message", "text"))
    ]
    if output["messages"].empty or not text_columns:
        output["flagged_messages"] = pd.DataFrame(columns=output["messages"].columns)
    else:
        combined = output["messages"][text_columns].fillna("").astype(str).agg(" ".join, axis=1)
        pattern = "|".join(re.escape(term) for term in SUSPICIOUS_KEYWORDS)
        output["flagged_messages"] = output["messages"][
            combined.str.contains(pattern, case=False, regex=True, na=False)
        ].copy()
    return output
