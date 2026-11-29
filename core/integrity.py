from __future__ import annotations

import csv
import hashlib
import importlib.metadata
import platform
import sqlite3
import sys
from datetime import datetime, timezone
from pathlib import Path


REGISTER_FIELDS = (
    "Evidence_ID",
    "File_Name",
    "Relative_Path",
    "Size_Bytes",
    "SHA256",
    "Acquisition_UTC",
    "Register_UTC",
    "Source",
    "Notes",
)


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as evidence_file:
        for chunk in iter(lambda: evidence_file.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def hash_evidence(evidence_root: Path, exclude_paths: tuple[Path, ...] = ()) -> list[dict[str, object]]:
    root = evidence_root.resolve()
    excluded = tuple(path.resolve() for path in exclude_paths)
    files = []
    for path in sorted(root.rglob("*")):
        if not path.is_file():
            continue
        resolved = path.resolve()
        if any(resolved == item or item in resolved.parents for item in excluded):
            continue
        files.append(
            {
                "path": path,
                "file": str(path.relative_to(root)),
                "name": path.name,
                "size": path.stat().st_size,
                "sha256": sha256_file(path),
            }
        )
    return files


def verify_hash(path: Path, expected_sha256: str) -> bool:
    return sha256_file(path).lower() == expected_sha256.strip().lower()


def export_evidence_register(
    evidence_root: Path,
    deliverables_dir: Path,
    hashes: list[dict[str, object]] | None = None,
    source_label: str | None = None,
) -> Path:
    deliverables_dir.mkdir(parents=True, exist_ok=True)
    entries = hashes if hashes is not None else hash_evidence(evidence_root, (deliverables_dir,))
    acquired = datetime.now(timezone.utc).isoformat(timespec="seconds")
    destination = deliverables_dir / "02_evidence_register.csv"
    with destination.open("w", newline="", encoding="utf-8-sig") as register_file:
        writer = csv.DictWriter(register_file, fieldnames=REGISTER_FIELDS)
        writer.writeheader()
        for index, item in enumerate(entries, start=1):
            writer.writerow(
                {
                    "Evidence_ID": f"EV-{index:03d}",
                    "File_Name": item["name"],
                    "Relative_Path": item["file"],
                    "Size_Bytes": item["size"],
                    "SHA256": item["sha256"],
                    "Acquisition_UTC": "",
                    "Register_UTC": acquired,
                    "Source": source_label or evidence_root.name,
                    "Notes": "Acquisition time and custody transfers were not supplied; source bytes were not modified by analysis.",
                }
            )
    return destination


def _package_versions() -> list[str]:
    versions = []
    for package in ("streamlit", "pandas", "Pillow"):
        try:
            versions.append(f"{package}=={importlib.metadata.version(package)}")
        except importlib.metadata.PackageNotFoundError:
            versions.append(f"{package}=not installed")
    return versions


def write_reproducibility_log(
    evidence_root: Path,
    deliverables_dir: Path,
    hashes: list[dict[str, object]],
    commands: list[str],
) -> Path:
    destination = deliverables_dir / "09_integrity_reproducibility.txt"
    output_paths = [
        deliverables_dir / "01_forensic_report.html",
        deliverables_dir / "02_evidence_register.csv",
        deliverables_dir / "04_master_timeline.csv",
    ]
    output_hashes = [
        (path.name, sha256_file(path)) for path in output_paths if path.is_file()
    ]
    lines = [
        "ANDROID DIGITAL EVIDENCE ANALYZER — INTEGRITY & REPRODUCIBILITY",
        f"Generated UTC: {datetime.now(timezone.utc).isoformat(timespec='seconds')}",
        f"Python: {platform.python_version()}",
        f"Python executable: {Path(sys.executable).name}",
        f"SQLite runtime: {sqlite3.sqlite_version}",
        f"Evidence source: {evidence_root.name}",
        "",
        "Libraries:",
        *[f"  {version}" for version in _package_versions()],
        "",
        "Commands / workflow:",
        *[f"  {index}. {command}" for index, command in enumerate(commands, start=1)],
        "",
        "Folder index:",
        "  app.py — Streamlit dashboard",
        "  core/ — acquisition helpers, artifact analysis, timeline and report generation",
        "  deliverables/01_forensic_report.html — structured investigation report",
        "  deliverables/02_evidence_register.csv — evidence inventory and SHA-256",
        "  deliverables/04_master_timeline.csv — normalized event timeline",
        "  deliverables/09_integrity_reproducibility.txt — this log",
        "",
        "Final evidence-file SHA-256 hashes (deliverables folder excluded):",
    ]
    if hashes:
        lines.extend(f"  {item['sha256']}  {item['file']}" for item in hashes)
    else:
        lines.append("  No evidence files found.")
    lines.extend(
        [
            "",
            "Generated deliverable SHA-256 hashes (this log excluded to avoid self-reference):",
        ]
    )
    if output_hashes:
        lines.extend(f"  {digest}  {name}" for name, digest in output_hashes)
    else:
        lines.append("  No report/register/timeline files available.")
    lines.extend(
        [
            "",
            "Reproduction notes:",
            "  Naive artifact timestamps are interpreted as UTC; timestamps carrying an explicit offset are converted to UTC.",
            "  A hash establishes byte-level identity, not acquisition authenticity or chain of custody.",
            "  The reproducibility log cannot include its own SHA-256 without a recursive/self-referential value.",
        ]
    )
    deliverables_dir.mkdir(parents=True, exist_ok=True)
    destination.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return destination
