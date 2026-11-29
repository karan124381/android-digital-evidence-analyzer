from __future__ import annotations

from datetime import datetime, timezone
from html import escape
from pathlib import Path

import pandas as pd


def _table(data: pd.DataFrame) -> str:
    if data.empty:
        return "<p class='empty'>No records available in the analyzed evidence.</p>"
    return data.to_html(index=False, border=0, classes="data-table", escape=True)


def _section(number: int, title: str, explanation: str, data: pd.DataFrame) -> str:
    return (
        f"<section><h2>{number}. {escape(title)}</h2>"
        f"<p>{escape(explanation)}</p>{_table(data)}</section>"
    )


def generate_html_report(
    evidence_root: Path,
    hashes: list[dict[str, object]],
    communications: dict[str, pd.DataFrame],
    media: list[dict[str, object]],
    timeline: pd.DataFrame | None = None,
    device_info: dict[str, str] | None = None,
    output_path: Path | None = None,
) -> Path:
    empty = pd.DataFrame()
    messages = communications.get("messages", empty)
    calls = communications.get("call_logs", empty)
    contacts = communications.get("contacts", empty)
    app_activity = communications.get("app_activity", empty)
    system_logs = communications.get("device_system_logs", empty)
    staging = communications.get("staging", empty)
    flagged = communications.get("flagged_messages", empty)
    media_table = pd.DataFrame(
        [
            {
                "File": item["name"],
                "Format": item.get("format"),
                "Resolution": item["resolution"],
                "Camera make": item.get("camera_make") or "Not available",
                "Camera model": item.get("camera_model") or "Not available",
                "EXIF timestamp": item.get("timestamp") or "Not available",
                "File size (bytes)": item.get("file_size"),
                "Metadata note": item.get("exif_error") or "",
            }
            for item in media
        ]
    )
    hash_table = pd.DataFrame(
        [
            {"File": item["file"], "Size (bytes)": item["size"], "SHA-256": item["sha256"]}
            for item in hashes
        ]
    )
    generated = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")
    device_table = pd.DataFrame(
        [{"Property": key, "Value": value} for key, value in (device_info or {}).items()]
    )
    timeline = timeline if timeline is not None else empty
    category_sections = [
        _section(1, "Messages", "SMS/message artifacts and keyword-based flagged alerts. Keyword matches require human review and do not establish intent.", messages),
        "<section><h2>2. Call Logs &amp; Contacts</h2><p>Call and contact records are displayed as separate source tables; no unsupported row-level join is inferred.</p><h3>Call logs</h3>"
        + _table(calls)
        + "<h3>Contacts</h3>"
        + _table(contacts)
        + "</section>",
        _section(3, "Media/EXIF", "Image properties and available EXIF values. EXIF timestamps and device clocks may be altered or misconfigured.", media_table),
        _section(4, "App Activity", "Application-related activity extracted from recognized SQLite tables.", app_activity),
        "<section><h2>5. Device/System Logs</h2><p>ADB properties and recognized system/event-log artifacts are reported separately.</p><h3>ADB device properties</h3>"
        + _table(device_table)
        + "<h3>System log records</h3>"
        + _table(system_logs)
        + "</section>",
        "<section><h2>6. Integrity/Staging</h2><p>SHA-256 inventory and recognized staging/file-activity rows. Staging labels are source-derived, not conclusions.</p><h3>Evidence file hashes</h3>"
        + _table(hash_table)
        + "<h3>Staging artifacts</h3>"
        + _table(staging)
        + "</section>",
        _section(7, "Flagged Messages", "Heuristic keyword matches included for analyst triage.", flagged),
        _section(8, "Master Timeline", "Chronologically sorted artifacts with normalized UTC timestamps.", timeline),
    ]
    body = f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>Android Digital Evidence Analyzer — Forensic Report</title>
<style>
body{{font:14px/1.55 Arial,sans-serif;color:#202b3c;max-width:1240px;margin:32px auto;padding:0 22px}}
h1{{color:#12345a;margin-bottom:4px}}h2{{border-bottom:2px solid #dce5ef;padding:7px 0;margin-top:30px}}
.meta,.summary,.callout{{background:#f2f6fa;padding:14px 18px;border-radius:8px}}
.summary{{display:flex;gap:24px;flex-wrap:wrap}}.summary strong{{display:block;font-size:21px;color:#135a8a}}
.data-table{{border-collapse:collapse;width:100%;font-size:12px;overflow-wrap:anywhere}}
.data-table th{{background:#e8eff6;text-align:left}}.data-table th,.data-table td{{padding:7px;border:1px solid #d5dee8;vertical-align:top}}
.data-table tr:nth-child(even){{background:#f8fafc}}.empty,.note{{color:#667085}}.note{{font-size:12px}}
</style></head><body>
<h1>Digital Forensic Examination Report</h1>
<p class="meta"><strong>Project:</strong> Android Digital Evidence Analyzer<br>
<strong>Report generated:</strong> {escape(generated)}<br>
<strong>Evidence source:</strong> {escape(evidence_root.name)}<br>
<strong>Scope:</strong> Review of provided SQLite artifacts, images/EXIF, device information, and staged files.</p>
<div class="summary">
<div><strong>{len(hashes)}</strong>Evidence files</div>
<div><strong>{sum(int(item['size']) for item in hashes):,}</strong>Evidence bytes</div>
<div><strong>{len(messages)}</strong>Messages</div>
<div><strong>{len(flagged)}</strong>Flagged messages</div>
<div><strong>{len(calls)}</strong>Calls</div>
<div><strong>{len(media)}</strong>Images</div>
<div><strong>{len(timeline)}</strong>Timeline events</div></div>
<h2>Case Summary, Scope & Method</h2>
<p>This report summarizes artifacts identified by the configured parsers in the selected evidence folder. SQLite databases were opened read-only; image metadata was inspected with Pillow; SHA-256 was calculated for each evidence file. The report does not imply that the examined data is complete, authentic, or attributable to a particular person.</p>
<p class="callout"><strong>Interpretation:</strong> Correlate artifacts across independent sources, document alternative explanations, and verify timestamps/time zones before drawing conclusions. A keyword flag is an investigative lead only.</p>
{''.join(category_sections)}
<h2>Limitations & Recommendations</h2>
<ul><li>This educational analyzer is not a validated acquisition tool and does not provide a complete forensic chain of custody or write-blocked acquisition.</li>
<li>Only recognized SQLite table aliases and supported image formats are parsed. Encrypted, deleted, unsupported, or malformed artifacts may be absent.</li>
<li>Naive timestamps are treated as UTC for timeline normalization; the source device timezone and clock accuracy are not independently validated.</li>
<li>For formal cases, preserve originals, document each transfer and handler, use validated forensic tools, independently verify hashes, redact sensitive data, and have a qualified examiner review findings.</li></ul>
<p class="note">Evidence register: 02_evidence_register.csv · Master timeline: 04_master_timeline.csv · Reproducibility log: 09_integrity_reproducibility.txt</p>
</body></html>"""
    destination = output_path or Path(__file__).resolve().parents[1] / "deliverables" / "01_forensic_report.html"
    destination.parent.mkdir(parents=True, exist_ok=True)
    destination.write_text(body, encoding="utf-8")
    return destination
