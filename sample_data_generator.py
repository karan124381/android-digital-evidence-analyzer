from __future__ import annotations

import sqlite3
from contextlib import closing
import json
from pathlib import Path

from PIL import Image, ImageDraw


def _create_demo_image(path: Path, color: tuple[int, int, int], label: str, timestamp: str) -> None:
    image = Image.new("RGB", (960, 640), color)
    draw = ImageDraw.Draw(image)
    draw.rectangle((30, 30, 930, 610), outline=(255, 255, 255), width=4)
    draw.text((60, 70), label, fill=(255, 255, 255))
    exif = Image.Exif()
    exif[272] = "Demo Android Device"
    exif[306] = timestamp.replace(":", "-", 2).replace(" ", "T")
    exif[36867] = timestamp
    image.save(path, format="JPEG", quality=90, exif=exif)


def generate_sample_data(output_dir: Path) -> Path:
    output_dir.mkdir(parents=True, exist_ok=True)
    database_path = output_dir / "android_evidence.db"
    with closing(sqlite3.connect(database_path)) as connection:
        connection.executescript(
            """
            CREATE TABLE IF NOT EXISTS sms (
                id INTEGER PRIMARY KEY, address TEXT, date TEXT, type TEXT, body TEXT
            );
            CREATE TABLE IF NOT EXISTS call_logs (
                id INTEGER PRIMARY KEY, number TEXT, date TEXT, duration_seconds INTEGER, type TEXT
            );
            CREATE TABLE IF NOT EXISTS contacts (
                id INTEGER PRIMARY KEY, name TEXT, phone TEXT, email TEXT
            );
            CREATE TABLE IF NOT EXISTS app_activity (
                id INTEGER PRIMARY KEY, timestamp TEXT, package_name TEXT, event TEXT, details TEXT
            );
            CREATE TABLE IF NOT EXISTS device_system_logs (
                id INTEGER PRIMARY KEY, timestamp TEXT, source TEXT, event TEXT, severity TEXT
            );
            CREATE TABLE IF NOT EXISTS staged_files (
                id INTEGER PRIMARY KEY, timestamp TEXT, file_name TEXT, action TEXT, location TEXT
            );
            DELETE FROM sms; DELETE FROM call_logs; DELETE FROM contacts;
            DELETE FROM app_activity; DELETE FROM device_system_logs; DELETE FROM staged_files;
            """
        )
        connection.executemany(
            "INSERT INTO sms (address, date, type, body) VALUES (?, ?, ?, ?)",
            [
                ("+1-555-0101", "2025-03-05 09:14:00", "received", "Can we meet near the station after work?"),
                ("+1-555-0102", "2025-03-05 10:32:00", "sent", "Please confirm the bank transfer reference."),
                ("+1-555-0101", "2025-03-05 11:08:00", "received", "I will send the password in a separate message."),
                ("+1-555-0103", "2025-03-06 15:45:00", "received", "Thanks, see you tomorrow."),
                ("+1-555-0102", "2025-03-07 08:20:00", "sent", "The report is ready for review."),
            ],
        )
        connection.executemany(
            "INSERT INTO call_logs (number, date, duration_seconds, type) VALUES (?, ?, ?, ?)",
            [
                ("+1-555-0101", "2025-03-05 09:00:00", 245, "Incoming"),
                ("+1-555-0102", "2025-03-05 10:10:00", 82, "Outgoing"),
                ("+1-555-0103", "2025-03-06 12:30:00", 0, "Missed"),
                ("+1-555-0101", "2025-03-07 17:20:00", 510, "Incoming"),
                ("+1-555-0102", "2025-03-08 14:02:00", 135, "Outgoing"),
            ],
        )
        connection.executemany(
            "INSERT INTO contacts (name, phone, email) VALUES (?, ?, ?)",
            [
                ("Alex Morgan", "+1-555-0101", "alex@example.test"),
                ("Taylor Reed", "+1-555-0102", "taylor@example.test"),
                ("Jordan Lee", "+1-555-0103", "jordan@example.test"),
            ],
        )
        connection.executemany(
            "INSERT INTO app_activity (timestamp, package_name, event, details) VALUES (?, ?, ?, ?)",
            [
                ("2025-03-05T08:55:00Z", "com.example.browser", "foreground", "Browser opened by demo user"),
                ("2025-03-05T09:05:00Z", "com.example.drive", "file_view", "Quarterly-plan-demo.pdf viewed"),
                ("2025-03-06T14:20:00Z", "com.example.files", "file_open", "Shared project folder opened"),
            ],
        )
        connection.executemany(
            "INSERT INTO device_system_logs (timestamp, source, event, severity) VALUES (?, ?, ?, ?)",
            [
                ("2025-03-05T08:50:00Z", "Android system", "Device unlocked", "info"),
                ("2025-03-05T09:02:00Z", "Android system", "Wi-Fi connected to DemoNetwork", "info"),
                ("2025-03-06T18:10:00Z", "Android system", "USB storage connection recorded (synthetic)", "notice"),
            ],
        )
        connection.executemany(
            "INSERT INTO staged_files (timestamp, file_name, action, location) VALUES (?, ?, ?, ?)",
            [
                ("2025-03-06T17:42:00Z", "quarterly-plan-demo.pdf", "copied (synthetic)", "Download/demo-transfer/"),
                ("2025-03-06T17:44:00Z", "archive-demo.zip", "created (synthetic)", "Download/demo-transfer/"),
            ],
        )
        connection.commit()

    images_dir = output_dir / "images"
    images_dir.mkdir(exist_ok=True)
    _create_demo_image(images_dir / "city_street.jpg", (55, 110, 150), "Demo photo - city street", "2025:03:05 09:30:00")
    _create_demo_image(images_dir / "park_visit.jpg", (75, 135, 95), "Demo photo - park visit", "2025:03:06 16:15:00")
    (output_dir / "README.txt").write_text(
        "Synthetic demonstration evidence generated by Android Digital Evidence Analyzer. "
        "All people, numbers, and records are fictional.\n",
        encoding="utf-8",
    )
    (output_dir / "device_info.json").write_text(
        json.dumps(
            {
                "serial": "DEMO-DEVICE-001",
                "manufacturer": "Demo Manufacturer",
                "model": "Synthetic Android Device",
                "android_version": "14 (synthetic)",
                "build_fingerprint": "demo/synthetic/device:14/DEMO/001:userdebug/test-keys",
                "note": "Fictional values created for demonstration only.",
            },
            indent=2,
        )
        + "\n",
        encoding="utf-8",
    )
    return output_dir


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description="Generate synthetic Android evidence for the demo.")
    parser.add_argument("output_dir", nargs="?", default="demo_evidence", type=Path)
    parser.add_argument(
        "--deliverables-dir",
        type=Path,
        default=Path(__file__).resolve().parent / "deliverables",
        help="Folder where the formal report, CSV exports, and reproducibility log are written.",
    )
    args = parser.parse_args()
    evidence_root = generate_sample_data(args.output_dir)
    from core.deliverables import generate_deliverables

    generate_deliverables(
        evidence_root,
        args.deliverables_dir,
        commands=[
            f"python sample_data_generator.py {args.output_dir}",
            "core.deliverables.generate_deliverables(evidence_root, deliverables/)",
        ],
        device_info=json.loads((evidence_root / "device_info.json").read_text(encoding="utf-8")),
    )
    print(f"Sample evidence generated in {args.output_dir.resolve()}")
    print(f"Deliverables generated in {args.deliverables_dir.resolve()}")
