from __future__ import annotations

import json
import tempfile
from pathlib import Path

import pandas as pd
import streamlit as st

from core.adb_extractor import AdbError, check_devices, collect_device_evidence
from core.db_analyzer import analyze_database
from core.deliverables import generate_deliverables, load_timeline
from core.integrity import hash_evidence
from core.media_analyzer import analyze_media
from core.timeline_builder import build_master_timeline
from sample_data_generator import generate_sample_data


PROJECT_ROOT = Path(__file__).resolve().parent
DELIVERABLES_DIR = PROJECT_ROOT / "deliverables"
TIMELINE_FIELDS = ["Timestamp_UTC", "Source", "Description", "Relevance", "Confidence"]

st.set_page_config(page_title="Android Digital Evidence Analyzer", page_icon="🔎", layout="wide")


def _set_evidence_root(path: Path) -> None:
    st.session_state["evidence_root"] = str(path.resolve())


def _evidence_root() -> Path | None:
    value = st.session_state.get("evidence_root")
    if not value:
        return None
    path = Path(value)
    return path if path.is_dir() else None


def _filter_table(data: pd.DataFrame, label: str, key: str) -> None:
    if data.empty:
        st.info(f"No {label.lower()} records were found.")
        return
    query = st.text_input(f"Search {label}", key=key).strip()
    filtered = data
    if query:
        mask = data.astype(str).apply(
            lambda column: column.str.contains(query, case=False, na=False, regex=False)
        ).any(axis=1)
        filtered = data[mask]
    st.caption(f"{len(filtered)} of {len(data)} records")
    st.dataframe(filtered, use_container_width=True, hide_index=True)


def _device_info(root: Path) -> dict[str, str]:
    path = root / "device_info.json"
    if not path.is_file():
        return {}
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        st.warning(f"Could not read device info: {exc}")
        return {}
    return {str(key): str(value) for key, value in data.items() if value}


st.title("Android Digital Evidence Analyzer")
st.caption("Digital Forensics PBL workspace · 5–7 minute demo flow: source → integrity → artifacts → timeline → report")

with st.sidebar:
    st.title("Evidence source")
    mode = st.radio(
        "Workspace mode",
        [
            "Demo Mode (Generate Sample Evidence)",
            "Local Evidence Folder Mode",
            "ADB Device Check",
        ],
    )

    if mode == "Demo Mode (Generate Sample Evidence)":
        if st.button("Generate Sample Evidence", type="primary", use_container_width=True):
            demo_dir = Path(tempfile.mkdtemp(prefix="android_pbl_demo_"))
            generate_sample_data(demo_dir)
            _set_evidence_root(demo_dir)
            st.success("Synthetic demo evidence generated.")
    elif mode == "Local Evidence Folder Mode":
        local_path = st.text_input("Evidence folder path")
        if st.button("Use Local Evidence Folder", use_container_width=True):
            candidate = Path(local_path).expanduser()
            if candidate.is_dir():
                _set_evidence_root(candidate)
                st.success("Local evidence folder selected.")
            else:
                st.error("That folder does not exist or is not accessible.")
    else:
        st.caption("Connect and authorize a device with Android Platform Tools (ADB).")
        if st.button("Check connected ADB devices", use_container_width=True):
            try:
                st.session_state["adb_devices"] = check_devices()
                st.session_state.pop("adb_error", None)
            except AdbError as exc:
                st.session_state["adb_error"] = str(exc)
                st.session_state["adb_devices"] = []

        if st.session_state.get("adb_error"):
            st.warning(st.session_state["adb_error"])
        devices = st.session_state.get("adb_devices", [])
        if devices:
            options = {
                f"{item['serial']} · {item.get('model') or 'Android device'} · Android {item.get('android_version') or 'unknown'}": item
                for item in devices
            }
            selected = st.selectbox("Connected device", list(options))
            st.json({key: value for key, value in options[selected].items() if key != "serial"})
            if st.button("Collect device info and camera media", type="primary", use_container_width=True):
                try:
                    collected = collect_device_evidence(options[selected]["serial"])
                    _set_evidence_root(collected)
                    st.success(f"Device evidence collected to {collected}")
                except AdbError as exc:
                    st.error(str(exc))
        elif "adb_devices" in st.session_state and not st.session_state.get("adb_error"):
            st.info("No authorized ADB devices found.")
        st.caption("ADB is optional. Camera pull failure is recorded while device properties remain available.")

root = _evidence_root()
if root is None:
    st.info("Choose an evidence source in the sidebar. Demo mode creates fictional artifacts for a guided presentation.")
    st.stop()

st.caption(f"Evidence folder: `{root}`")
try:
    files = hash_evidence(root, (DELIVERABLES_DIR,))
    communications = analyze_database(root)
    media = analyze_media(root)
    timeline = build_master_timeline(communications, media)
except (OSError, ValueError, RuntimeError) as exc:
    st.error(f"Evidence analysis could not be completed: {exc}")
    st.stop()

device_info = _device_info(root)
register_df = pd.DataFrame(
    [
        {
            "Evidence_ID": f"EV-{index:03d}",
            "File_Name": item["name"],
            "Relative_Path": item["file"],
            "Size_Bytes": item["size"],
            "SHA256": item["sha256"],
        }
        for index, item in enumerate(files, start=1)
    ],
    columns=["Evidence_ID", "File_Name", "Relative_Path", "Size_Bytes", "SHA256"],
)

integrity_tab, analysis_tab, timeline_tab, deliverables_tab = st.tabs(
    [
        "1. Evidence Register & SHA-256 Integrity",
        "2. 6-Category Evidence Analysis",
        "3. Master Timeline",
        "4. Deliverables & Report Export",
    ]
)

with integrity_tab:
    st.subheader("Evidence register and file integrity")
    first, second = st.columns(2)
    first.metric("Evidence files", len(files))
    second.metric("Total evidence size", f"{sum(int(item['size']) for item in files):,} bytes")
    st.caption("Hashes are calculated from the selected source. Generated deliverables are excluded from evidence inventory.")
    st.dataframe(register_df, use_container_width=True, hide_index=True)
    if not files:
        st.info("No evidence files found in the selected folder.")

with analysis_tab:
    st.subheader("Six evidence categories")
    flagged = communications.get("flagged_messages", pd.DataFrame())
    messages = communications.get("messages", pd.DataFrame())
    calls = communications.get("call_logs", pd.DataFrame())
    contacts = communications.get("contacts", pd.DataFrame())
    app_activity = communications.get("app_activity", pd.DataFrame())
    system_logs = communications.get("device_system_logs", pd.DataFrame())
    staging = communications.get("staging", pd.DataFrame())

    with st.expander("1 · Messages and flagged alerts", expanded=True):
        st.caption("Keyword-based alerts are leads for human review, not conclusions about intent.")
        st.markdown("**Flagged messages**")
        _filter_table(flagged, "flagged messages", "flagged_search")
        st.markdown("**All messages**")
        _filter_table(messages, "messages", "messages_search")

    with st.expander("2 · Call Logs & Contacts"):
        calls_column, contacts_column = st.columns(2)
        with calls_column:
            st.markdown("**Call logs**")
            _filter_table(calls, "call logs", "calls_search")
            type_column = next(
                (column for column in calls.columns if str(column).lower() in {"type", "call_type"}),
                None,
            )
            if type_column and not calls.empty:
                st.markdown("**Call types**")
                st.bar_chart(calls[type_column].fillna("Unknown").astype(str).value_counts())
        with contacts_column:
            st.markdown("**Contacts**")
            _filter_table(contacts, "contacts", "contacts_search")

    with st.expander("3 · Media / EXIF"):
        if not media:
            st.info("No supported images found.")
        for item in media:
            image_col, metadata_col = st.columns([1, 2])
            with image_col:
                st.image(str(item["path"]), caption=item["name"], use_container_width=True)
            with metadata_col:
                st.write(
                    {
                        "Format": item.get("format"),
                        "Resolution": item["resolution"],
                        "Camera make": item.get("camera_make") or "Not available",
                        "Camera model": item.get("camera_model") or "Not available",
                        "Timestamp": item.get("timestamp") or "Not available",
                        "File size (bytes)": item.get("file_size"),
                        "Metadata note": item.get("exif_error"),
                    }
                )

    with st.expander("4 · App Activity"):
        _filter_table(app_activity, "app activity", "app_search")

    with st.expander("5 · Device / System Logs"):
        if device_info:
            st.markdown("**ADB device properties**")
            st.json(device_info)
        else:
            st.info("No structured ADB device information found in this evidence folder.")
        _filter_table(system_logs, "device/system logs", "system_search")
        text_logs = [
            path for path in root.rglob("*")
            if path.is_file() and path.suffix.lower() in {".log", ".txt"}
            and path.name not in {"README.txt", "camera_media_collection.txt"}
        ]
        if text_logs:
            st.markdown("**Text log files**")
            for path in text_logs:
                with st.expander(path.relative_to(root).as_posix()):
                    st.code(path.read_text(encoding="utf-8", errors="replace")[:20000])

    with st.expander("6 · Integrity / Staging"):
        st.markdown("**Recognized staging and file-activity records**")
        _filter_table(staging, "staging records", "staging_search")
        st.markdown("**Evidence inventory**")
        st.dataframe(register_df, use_container_width=True, hide_index=True)

with timeline_tab:
    st.subheader("Master timeline (UTC)")
    st.caption("Naive source timestamps are assumed UTC. Offset-bearing times are converted to UTC; validate device clock and timezone independently.")
    timeline_display = timeline.reindex(columns=TIMELINE_FIELDS)
    if timeline_display.empty:
        st.info("No supported timestamped events were identified.")
    else:
        st.dataframe(timeline_display, use_container_width=True, hide_index=True)
    st.download_button(
        "Download timeline CSV",
        data=timeline_display.to_csv(index=False).encode("utf-8-sig"),
        file_name="04_master_timeline.csv",
        mime="text/csv",
    )

with deliverables_tab:
    st.subheader("Formal PBL deliverables")
    st.write("Generate the report, evidence register, master timeline, and reproducibility log in the project `deliverables/` folder.")
    if st.button("Generate all deliverables", type="primary"):
        try:
            outputs = generate_deliverables(
                root,
                DELIVERABLES_DIR,
                device_info=device_info,
                commands=[
                    "python -m streamlit run app.py",
                    "Streamlit UI: Generate Sample Evidence / select Local Evidence Folder / collect via ADB",
                    "core.deliverables.generate_deliverables(evidence_root, deliverables/)",
                    "SHA-256 computed over source evidence; SQLite opened read-only",
                ],
            )
            st.session_state["deliverables_generated"] = True
            st.success("All requested deliverables generated.")
            for label, path in outputs.items():
                st.caption(f"{label}: {path}")
        except (OSError, ValueError, RuntimeError) as exc:
            st.error(f"Could not generate deliverables: {exc}")

    expected_outputs = {
        "Forensic report": DELIVERABLES_DIR / "01_forensic_report.html",
        "Evidence register": DELIVERABLES_DIR / "02_evidence_register.csv",
        "Master timeline": DELIVERABLES_DIR / "04_master_timeline.csv",
        "Integrity / reproducibility": DELIVERABLES_DIR / "09_integrity_reproducibility.txt",
    }
    if st.session_state.get("deliverables_generated") or all(path.is_file() for path in expected_outputs.values()):
        for label, path in expected_outputs.items():
            if path.is_file():
                st.markdown(f"**{label}:** `{path}`")
                st.download_button(
                    f"Download {label}",
                    data=path.read_bytes(),
                    file_name=path.name,
                    mime="text/html" if path.suffix == ".html" else "text/csv" if path.suffix == ".csv" else "text/plain",
                    key=f"download_{path.name}",
                )
            else:
                st.warning(f"{label} has not been generated yet.")
    else:
        st.info("Generate the deliverables to populate the project deliverables folder and enable downloads.")
