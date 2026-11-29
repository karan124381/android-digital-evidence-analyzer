from __future__ import annotations

import re
from pathlib import Path

import pandas as pd


TIMELINE_FIELDS = ("Timestamp_UTC", "Source", "Description", "Relevance", "Confidence")
TIMESTAMP_COLUMNS = (
    "date",
    "timestamp",
    "time",
    "datetime",
    "date_created",
    "created_at",
    "event_time",
    "date_sent",
)


def _column_by_name(frame: pd.DataFrame, candidates: tuple[str, ...]) -> str | None:
    lowered = {str(column).lower(): column for column in frame.columns}
    return next((lowered[name] for name in candidates if name in lowered), None)


def _to_utc(value: object) -> tuple[pd.Timestamp | None, str]:
    if value is None or pd.isna(value):
        return None, "Low"
    try:
        if isinstance(value, (int, float)) or (
            isinstance(value, str) and value.strip().replace(".", "", 1).isdigit()
        ):
            numeric = float(value)
            unit = "ms" if abs(numeric) >= 100_000_000_000 else "s"
            parsed = pd.to_datetime(numeric, unit=unit, utc=True, errors="coerce")
            confidence = "Medium"
        else:
            text = str(value).strip()
            if not text:
                return None, "Low"
            if len(text) >= 19 and text[4:5] == ":" and text[7:8] == ":":
                text = f"{text[:4]}-{text[5:7]}-{text[8:]}"
            parsed = pd.to_datetime(text, utc=True, errors="coerce")
            confidence = "High" if re.search(r"(?:[zZ]|[+-]\d{2}:?\d{2})$", text) else "Medium"
        if pd.isna(parsed):
            return None, "Low"
        return parsed, confidence
    except (TypeError, ValueError, OverflowError):
        return None, "Low"


def build_master_timeline(
    communications: dict[str, pd.DataFrame],
    media: list[dict[str, object]],
    deliverables_dir: Path | None = None,
) -> pd.DataFrame:
    events: list[dict[str, str]] = []
    category_specs = (
        ("messages", "SMS", "Message artifact"),
        ("call_logs", "Call log", "Call record"),
        ("app_activity", "App activity", "Application activity"),
        ("device_system_logs", "Device/system log", "System event"),
        ("staging", "File staging", "File activity"),
    )
    for key, source, description_prefix in category_specs:
        frame = communications.get(key, pd.DataFrame())
        time_column = _column_by_name(frame, TIMESTAMP_COLUMNS)
        if frame.empty or time_column is None:
            continue
        for _, row in frame.iterrows():
            timestamp, confidence = _to_utc(row.get(time_column))
            if timestamp is None:
                continue
            details = "; ".join(
                f"{column}: {row[column]}"
                for column in frame.columns
                if column != time_column and pd.notna(row.get(column))
            )
            desc = description_prefix if not details else f"{description_prefix} — {details}"
            relevance = (
                "Keyword match: flagged for review"
                if key == "messages" and bool(
                    communications.get("flagged_messages", pd.DataFrame()).index.isin([row.name]).any()
                )
                else "Contextual artifact; interpret with corroborating evidence"
            )
            events.append(
                {
                    "Timestamp_UTC": timestamp.isoformat(),
                    "Source": source,
                    "Description": desc,
                    "Relevance": relevance,
                    "Confidence": confidence,
                }
            )

    for item in media:
        timestamp, confidence = _to_utc(item.get("timestamp"))
        if timestamp is None:
            continue
        events.append(
            {
                "Timestamp_UTC": timestamp.isoformat(),
                "Source": "Image EXIF",
                "Description": f"Image timestamp for {item['name']} ({item['resolution']})",
                "Relevance": "Media metadata; device clock/timezone not independently verified",
                "Confidence": confidence,
            }
        )

    timeline = pd.DataFrame(events, columns=TIMELINE_FIELDS)
    if not timeline.empty:
        timeline["_sort"] = pd.to_datetime(timeline["Timestamp_UTC"], utc=True, errors="coerce")
        timeline = timeline.sort_values("_sort", kind="stable").drop(columns="_sort").reset_index(drop=True)
    if deliverables_dir is not None:
        deliverables_dir.mkdir(parents=True, exist_ok=True)
        timeline.to_csv(deliverables_dir / "04_master_timeline.csv", index=False, encoding="utf-8-sig")
    return timeline
