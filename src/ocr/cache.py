"""Disk cache for raw OCR engine outputs keyed by engine, version, and image SHA-256."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any

from src.ocr.base import OCRBox, OCREngine


def compute_image_sha256(image_path: Path) -> str:
    """Return the hex SHA-256 digest of an image file."""
    return hashlib.sha256(image_path.read_bytes()).hexdigest()


def get_cache_path(
    cache_dir: Path,
    engine_name: str,
    engine_version: str,
    image_sha256: str,
) -> Path:
    """Build the cache file path ``experiments/cache/<engine>-<version>/<image_sha256>.json``."""
    safe_engine = f"{engine_name}-{engine_version}".replace("/", "_")
    return cache_dir / safe_engine / f"{image_sha256}.json"


def load_cached_ocr(cache_path: Path) -> tuple[list[OCRBox], float] | None:
    """Load cached OCR boxes and original OCR duration if the cache file exists."""
    if not cache_path.exists():
        return None
    data = json.loads(cache_path.read_text(encoding="utf-8"))
    boxes: list[OCRBox] = [
        (
            str(item["text"]),
            (
                float(item["bounding_box"][0]),
                float(item["bounding_box"][1]),
                float(item["bounding_box"][2]),
                float(item["bounding_box"][3]),
            ),
            float(item["confidence"]),
        )
        for item in data.get("boxes", [])
    ]
    ocr_seconds = float(data.get("ocr_seconds", 0.0))
    return boxes, ocr_seconds


def save_cached_ocr(
    cache_path: Path,
    boxes: list[OCRBox],
    engine_name: str,
    engine_version: str,
    image_sha256: str,
    ocr_seconds: float,
    preprocessing: dict[str, Any] | None = None,
) -> None:
    """Persist raw OCR output, engine metadata, preprocessing settings, and timing."""
    cache_path.parent.mkdir(parents=True, exist_ok=True)
    payload = {
        "engine_name": engine_name,
        "engine_version": engine_version,
        "image_sha256": image_sha256,
        "preprocessing": preprocessing or {"mode": "none"},
        "ocr_seconds": round(ocr_seconds, 4),
        "boxes": [
            {
                "text": text,
                "bounding_box": [bbox[0], bbox[1], bbox[2], bbox[3]],
                "confidence": conf,
            }
            for text, bbox, conf in boxes
        ],
    }
    cache_path.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")


def extract_with_cache(
    engine: OCREngine,
    image_path: Path,
    cache_dir: Path,
    preprocessing: dict[str, Any] | None = None,
) -> tuple[list[OCRBox], float, bool]:
    """Return ``(boxes, ocr_seconds, cache_hit)`` using disk cache when available."""
    import time

    image_sha256 = compute_image_sha256(image_path)
    cache_path = get_cache_path(cache_dir, engine.name, engine.version, image_sha256)
    cached = load_cached_ocr(cache_path)
    if cached is not None:
        boxes, ocr_seconds = cached
        return boxes, ocr_seconds, True

    t0 = time.perf_counter()
    boxes = engine.extract(image_path)
    ocr_seconds = time.perf_counter() - t0
    save_cached_ocr(
        cache_path=cache_path,
        boxes=boxes,
        engine_name=engine.name,
        engine_version=engine.version,
        image_sha256=image_sha256,
        ocr_seconds=ocr_seconds,
        preprocessing=preprocessing,
    )
    return boxes, ocr_seconds, False
