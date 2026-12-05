"""PaddleOCR 3.7.0 engine wrapper implementing the OCREngine interface."""

from __future__ import annotations

from importlib.metadata import version as pkg_version
from pathlib import Path
from typing import Any

from paddleocr import PaddleOCR

from src.ocr.base import OCRBox, OCREngine


class PaddleOCREngine(OCREngine):
    """Wrapper around PaddleOCR 3.x returning standardized OCRBox tuples."""

    def __init__(self, lang: str = "en", enable_mkldnn: bool = False) -> None:
        self.name = "paddleocr"
        self.version = pkg_version("paddleocr")
        self._ocr = PaddleOCR(
            use_doc_orientation_classify=False,
            use_doc_unwarping=False,
            use_textline_orientation=False,
            enable_mkldnn=enable_mkldnn,
            lang=lang,
        )

    def extract(self, image_path: Path) -> list[OCRBox]:
        """Extract text boxes from ``image_path`` using PaddleOCR.predict."""
        results: list[dict[str, Any]] = self._ocr.predict(str(image_path))
        if not results:
            return []
        res0 = results[0]
        texts = res0.get("rec_texts", [])
        scores = res0.get("rec_scores", [])
        boxes = res0.get("rec_boxes", [])

        output: list[OCRBox] = []
        for text, box, score in zip(texts, boxes, scores):
            x1, y1, x2, y2 = (float(box[0]), float(box[1]), float(box[2]), float(box[3]))
            output.append((str(text).strip(), (x1, y1, x2, y2), float(score)))
        return output
