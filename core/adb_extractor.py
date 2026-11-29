from __future__ import annotations

import json
import shutil
import subprocess
from pathlib import Path


class AdbError(RuntimeError):
    """Raised when an ADB check or collection operation cannot complete."""


def _adb_path() -> str:
    executable = shutil.which("adb")
    if not executable:
        raise AdbError("ADB was not found on PATH. Install Android Platform Tools to use device features.")
    return executable


def _run_adb(args: list[str], timeout: int = 30) -> str:
    try:
        result = subprocess.run(
            [_adb_path(), *args],
            capture_output=True,
            text=True,
            timeout=timeout,
            check=False,
        )
    except subprocess.TimeoutExpired as exc:
        raise AdbError(f"ADB command timed out after {timeout} seconds.") from exc
    except OSError as exc:
        raise AdbError(f"Could not start ADB: {exc}") from exc
    if result.returncode:
        detail = result.stderr.strip() or result.stdout.strip() or "unknown ADB error"
        raise AdbError(detail)
    return result.stdout.strip()


def _device_properties(serial: str) -> dict[str, str]:
    properties = _run_adb(["-s", serial, "shell", "getprop"])
    parsed = {}
    for line in properties.splitlines():
        if line.startswith("[") and "]:" in line:
            key, _, value = line[1:].partition("]:")
            parsed[key] = value.strip().strip("[]")
    return {
        "model": parsed.get("ro.product.model", ""),
        "manufacturer": parsed.get("ro.product.manufacturer", ""),
        "android_version": parsed.get("ro.build.version.release", ""),
        "build_fingerprint": parsed.get("ro.build.fingerprint", ""),
        "properties": properties,
    }


def check_devices() -> list[dict[str, str]]:
    output = _run_adb(["devices", "-l"])
    devices = []
    for line in output.splitlines()[1:]:
        fields = line.strip().split()
        if len(fields) < 2 or fields[1] != "device":
            continue
        metadata = {}
        for field in fields[2:]:
            if ":" in field:
                key, value = field.split(":", 1)
                metadata[key] = value
        try:
            properties = _device_properties(fields[0])
        except AdbError as exc:
            properties = {"model": metadata.get("model", ""), "android_version": "", "error": str(exc)}
        devices.append(
            {
                "serial": fields[0],
                "model": properties.get("model") or metadata.get("model", ""),
                "manufacturer": properties.get("manufacturer", ""),
                "android_version": properties.get("android_version", ""),
                "build_fingerprint": properties.get("build_fingerprint", ""),
                **({"error": properties["error"]} if properties.get("error") else {}),
            }
        )
    return devices


def collect_device_evidence(serial: str, output_dir: Path | None = None) -> Path:
    if not serial or any(char.isspace() for char in serial):
        raise AdbError("A valid connected device serial is required.")
    device_dir = (output_dir or Path.cwd() / "adb_evidence" / serial).resolve()
    device_dir.mkdir(parents=True, exist_ok=True)

    properties = _device_properties(serial)
    (device_dir / "device_getprop.txt").write_text(properties["properties"], encoding="utf-8")
    device_summary = {key: value for key, value in properties.items() if key != "properties"}
    device_summary["serial"] = serial
    (device_dir / "device_info.json").write_text(
        json.dumps(device_summary, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )

    camera_dir = device_dir / "camera_media"
    camera_dir.mkdir(parents=True, exist_ok=True)
    try:
        _run_adb(["-s", serial, "pull", "/sdcard/DCIM/Camera", str(camera_dir)], timeout=120)
    except AdbError as exc:
        (device_dir / "camera_media_collection.txt").write_text(
            f"Camera media was not collected: {exc}\n", encoding="utf-8"
        )
    return device_dir
