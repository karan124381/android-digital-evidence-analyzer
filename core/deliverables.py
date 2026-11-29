from __future__ import annotations

from pathlib import Path

import pandas as pd

from core.db_analyzer import analyze_database
from core.integrity import export_evidence_register, hash_evidence, write_reproducibility_log
from core.media_analyzer import analyze_media
from core.report_generator import generate_html_report
from core.timeline_builder import build_master_timeline


def generate_deliverables(
    evidence_root: Path,
    deliverables_dir: Path,
    commands: list[str] | None = None,
    device_info: dict[str, str] | None = None,
) -> dict[str, Path]:
    evidence_root = evidence_root.resolve()
    deliverables_dir = deliverables_dir.resolve()
    deliverables_dir.mkdir(parents=True, exist_ok=True)

    hashes = hash_evidence(evidence_root, (deliverables_dir,))
    communications = analyze_database(evidence_root)
    media = analyze_media(evidence_root)
    timeline = build_master_timeline(communications, media, deliverables_dir)
    register = export_evidence_register(evidence_root, deliverables_dir, hashes)
    report = generate_html_report(
        evidence_root,
        hashes,
        communications,
        media,
        timeline=timeline,
        device_info=device_info,
        output_path=deliverables_dir / "01_forensic_report.html",
    )
    log = write_reproducibility_log(
        evidence_root,
        deliverables_dir,
        hashes,
        commands
        or [
            "python sample_data_generator.py [evidence_folder] (for synthetic demo evidence)",
            "streamlit run app.py",
            "Generate deliverables from the Deliverables & Report Export dashboard tab",
        ],
    )
    return {
        "report": report,
        "register": register,
        "timeline": deliverables_dir / "04_master_timeline.csv",
        "integrity_log": log,
    }


def load_timeline(path: Path) -> pd.DataFrame:
    if not path.is_file():
        return pd.DataFrame(columns=["Timestamp_UTC", "Source", "Description", "Relevance", "Confidence"])
    return pd.read_csv(path)
