"""Engine-agnostic OCR interface for Phase 2."""

from __future__ import annotations

from abc import ABC, abstractmethod
from pathlib import Path
from typing import TypeAlias

BoundingBox: TypeAlias = tuple[float, float, float, float]
OCRBox: TypeAlias = tuple[str, BoundingBox, float]


class OCREngine(ABC):
    """Abstract base class for OCR engines.

    Every engine returns a list of ``(text, bounding_box, confidence)`` tuples
    where ``bounding_box`` is ``(x1, y1, x2, y2)`` in pixel coordinates.
    """

    name: str
    version: str

    @abstractmethod
    def extract(self, image_path: Path) -> list[OCRBox]:
        """Run OCR on an image file and return ``(text, bounding_box, confidence)``."""
        raise NotImplementedError
