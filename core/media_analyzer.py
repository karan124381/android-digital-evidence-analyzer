from __future__ import annotations

from pathlib import Path

from PIL import Image, UnidentifiedImageError


IMAGE_EXTENSIONS = {".jpg", ".jpeg", ".png", ".webp", ".bmp", ".tif", ".tiff"}


def analyze_media(evidence_root: Path) -> list[dict[str, object]]:
    results = []
    for path in sorted(evidence_root.rglob("*")):
        if not path.is_file() or path.suffix.lower() not in IMAGE_EXTENSIONS:
            continue
        try:
            with Image.open(path) as image:
                width, height = image.size
                exif = image.getexif()
                camera_model = exif.get(272)
                timestamp = exif.get(36867) or exif.get(306)
                make = exif.get(271)
                software = exif.get(305)
                results.append(
                    {
                        "path": path,
                        "name": str(path.relative_to(evidence_root)),
                        "resolution": f"{width} × {height}",
                        "width": width,
                        "height": height,
                        "camera_model": str(camera_model) if camera_model else None,
                        "camera_make": str(make) if make else None,
                        "software": str(software) if software else None,
                        "timestamp": str(timestamp) if timestamp else None,
                        "format": image.format or path.suffix.lstrip(".").upper(),
                        "file_size": path.stat().st_size,
                        "exif_error": None if exif else "No EXIF metadata is present.",
                    }
                )
        except (OSError, UnidentifiedImageError, ValueError) as exc:
            results.append(
                {
                    "path": path,
                    "name": str(path.relative_to(evidence_root)),
                    "resolution": "Unavailable",
                    "width": None,
                    "height": None,
                    "camera_model": None,
                    "camera_make": None,
                    "software": None,
                    "timestamp": None,
                    "format": path.suffix.lstrip(".").upper(),
                    "file_size": path.stat().st_size,
                    "exif_error": f"Image metadata could not be read: {exc}",
                }
            )
    return results
