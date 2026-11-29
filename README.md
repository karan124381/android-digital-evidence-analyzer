# android-digital-evidence-analyzer

## Android Digital Evidence Analyzer — Digital Forensics PBL Workspace

A local-first, project-based-learning workspace for a short Android evidence review demonstration and formal digital-forensics exports. It analyzes instructor-provided or synthetic evidence, calculates SHA-256 digests, correlates supported timestamps into a UTC timeline, and produces a structured HTML report.

> **Use and evidentiary limitations:** Use only evidence and devices you are authorized to examine. This educational utility is not a validated forensic acquisition suite, does not create a complete chain-of-custody record, and does not replace write-blocked acquisition or examiner validation. Preserve original evidence and work from verified copies. Keyword alerts and inferred event descriptions are investigative leads, not proof of intent or attribution.

## Requirements and tool versions

- Python 3.10 or later (tested with Python 3.11)
- Streamlit `>=1.32`
- Pandas `>=2.0,<3.0`
- Pillow `>=10.0`
- SQLite3 from the Python standard library
- Optional: Android Platform Tools (`adb`) on `PATH` for device checks and camera-media collection

The generated `deliverables/09_integrity_reproducibility.txt` records the active Python, SQLite, Streamlit, Pandas, and Pillow versions and the workflow commands. For a fixed environment, retain the generated log with the project package.

## Setup and run

Windows PowerShell:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python sample_data_generator.py
streamlit run app.py
```

The generator writes synthetic evidence to `demo_evidence/` and produces the formal exports in `deliverables/`. Alternatively, start the dashboard and use **Demo Mode (Generate Sample Evidence)**, or select an existing **Local Evidence Folder Mode** source. The UI's **Generate all deliverables** button writes to the project `deliverables/` directory. No ADB installation is required for demo or local-folder analysis.

### Suggested 5–7 minute demonstration

1. Generate synthetic evidence and explain that all people, identifiers, and events are fictional.
2. Show file inventory and SHA-256 values; explain that a digest demonstrates byte identity, not provenance.
3. Review flagged messages and communications, then compare app/system and file-staging artifacts.
4. Open image EXIF fields and discuss metadata/timezone caveats.
5. Review the chronological master timeline and its confidence/relevance labels.
6. Generate and download the report, evidence register, timeline, and reproducibility log.

## PBL workspace folder index

```text
app.py                              Streamlit dashboard / demo narrative
core/
  adb_extractor.py                  Optional ADB device details and media pull
  db_analyzer.py                    Read-only SQLite artifact parsing and keyword flags
  deliverables.py                   Coordinated export workflow
  integrity.py                      SHA-256, evidence register, reproducibility record
  media_analyzer.py                 Image and EXIF metadata
  report_generator.py               Structured six-category HTML forensic report
  timeline_builder.py               UTC-normalized master timeline and CSV export
sample_data_generator.py            Fictional SQLite, EXIF images, and export CLI
demo_evidence/                      Generated synthetic evidence (after setup command)
deliverables/
  01_forensic_report.html           Case scope, methods, categories, findings tables, limits
  02_evidence_register.csv          Evidence inventory, byte sizes, SHA-256, register time, custody note
  04_master_timeline.csv            Timestamp_UTC, Source, Description, Relevance, Confidence
  09_integrity_reproducibility.txt  Versions, commands/workflow, folder index, final hashes
requirements.txt                    Runtime dependency declarations
```

The deliverables directory is created/populated by `sample_data_generator.py` or the dashboard export action. Since source acquisition details were not provided by the demo/local-folder workflow, `Acquisition_UTC` is intentionally blank and the register time is recorded separately; this is not a complete chain-of-custody form. The reproducibility record lists evidence hashes and hashes of the report/register/timeline; it omits its own digest to avoid a self-referential hash.

## Analysis and timeline conventions

- SQLite is opened read-only. Recognized table names include `sms`/`messages`, `call_logs`/`calls`, `contacts`, `app_activity`/`app_usage`, `device_system_logs`/`system_logs`, and `staged_files`/`file_activity`.
- Message flags are case-insensitive matches for terms such as `password`, `bank`, `transfer`, `crypto`, `weapon`, `delete`, or `hide`. An alert is not an accusation.
- Supported images are inspected for dimensions and available EXIF make/model/software/timestamp values. Missing EXIF is reported without treating it as an error.
- Timestamped database events and image EXIF dates are sorted chronologically. Explicit UTC offsets are converted to UTC. **Naive timestamps are assumed to be UTC** because source timezone/device-clock settings cannot be established from the timestamp alone; this assumption must be checked before formal conclusions. Numeric epoch times use a seconds-versus-milliseconds magnitude heuristic.
- Timeline confidence is **High** for successfully parsed timestamps with an explicit timezone offset and **Medium** for parsed naive/epoch values; **Low** is reserved for unparseable timestamps (which are omitted from the timeline). Confidence describes timestamp parsing, not truth or source authenticity.
- ADB collection records device properties and attempts to pull `/sdcard/DCIM/Camera`. A missing ADB executable is an explicit UI warning; a camera pull failure is recorded while device properties are retained.
- Generated deliverables are excluded from evidence-file hashing, including when a selected source folder is the project root.

## Evidence handling and interpretation

Keep originals unchanged, document who supplied and handled each item, record acquisition details and timezones separately, and verify hashes independently. Review source schemas before interpreting fields. Redact personal data from presentation copies. This workspace does not parse encrypted/deleted SQLite content, recover unallocated files, provide full Android filesystem extraction, authenticate device time, or guarantee chain of custody. Correlate artifacts from independent validated tools and document evidence that challenges as well as supports a hypothesis.

The companion PBL brief's remaining submissions—proposal/plan, acquisition and custody logs, artifact worksheets, numbered screenshots/exhibit book, 8–12 slide presentation, demonstration record, individual contribution statements, peer review, and signed QA checklist—require team-specific authorship and are not fabricated by this analyzer.
