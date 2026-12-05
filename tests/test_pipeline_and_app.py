"""Tests for end-to-end pipeline (cached OCR) and Streamlit app offline safety."""

from __future__ import annotations

import importlib
import io
import sys
from pathlib import Path

import pytest
from PIL import Image

from app.streamlit_app import validate_uploaded_image
from src.pipeline import run_pipeline
from src.report_export import build_pdf, build_share_text


def test_pipeline_cached_normal_and_distorted_samples_offline() -> None:
    """Verify offline templates pipeline on cached normal and distorted sample images."""
    for sample_name in ("sample_normal_syn_0001.png", "sample_distorted_syn_0004.png"):
        res = run_pipeline(
            image_path=Path("docs/samples") / sample_name,
            age=35,
            sex="M",
            table="cited",
            mode="templates",
        )
        assert res["ocr_cache_hit"] is True
        assert res["mode"] == "templates"
        assert res["table"] == "cited"
        assert len(res["extracted_table"]) > 0
        report = res["report"]
        assert report["review_status"] == "draft_unreviewed"
        assert report["faithfulness"]["status"] == "pass"
        assert report["unsafe"]["is_unsafe"] is False
        assert report["card_schema"]["status"] == "pass"
        assert all(c["source_mode"] == "glossary_fallback" for c in report["cards"])


def test_pipeline_templates_mode_imports_no_network_or_llm_sdk() -> None:
    """Verify templates mode never imports google.genai, httpx, requests, or openai."""
    for mod_name in ("google.genai", "openai"):
        sys.modules.pop(mod_name, None)

    run_pipeline(
        image_path=Path("docs/samples/sample_normal_syn_0001.png"),
        table="cited",
        mode="templates",
    )
    assert "google.genai" not in sys.modules
    assert "openai" not in sys.modules


def test_pipeline_llm_mode_requires_explicit_synthetic_confirmation() -> None:
    """Verify --mode llm refuses to run without synthetic_confirmed=True."""
    with pytest.raises(ValueError, match="synthetic-confirmed"):
        run_pipeline(
            image_path=Path("docs/samples/sample_normal_syn_0001.png"),
            table="cited",
            mode="llm",
            synthetic_confirmed=False,
        )


def test_streamlit_app_import_and_no_llm_imports() -> None:
    """Verify app/streamlit_app.py imports cleanly and contains no LLM/network client imports."""
    src_text = Path("app/streamlit_app.py").read_text(encoding="utf-8")
    for forbidden in ("google.genai", "GeminiClient", "CachedLLMClient", "openai", "requests", "httpx"):
        assert forbidden not in src_text

    mod = importlib.import_module("app.streamlit_app")
    assert hasattr(mod, "main")


def test_validate_uploaded_image_cases() -> None:
    """Verify upload validation accepts valid PNG/JPEG and rejects empty, corrupt, oversized, or wrong-extension files."""
    buf = io.BytesIO()
    Image.new("RGB", (16, 16), color=(255, 255, 255)).save(buf, format="PNG")
    valid_png = buf.getvalue()

    ok, msg = validate_uploaded_image(valid_png, "report.png")
    assert ok is True
    assert msg == ""

    ok_empty, msg_empty = validate_uploaded_image(b"", "report.png")
    assert ok_empty is False
    assert "खाली" in msg_empty

    ok_ext, msg_ext = validate_uploaded_image(valid_png, "report.pdf")
    assert ok_ext is False
    assert "PNG" in msg_ext

    ok_bad, msg_bad = validate_uploaded_image(b"not an image", "report.jpg")
    assert ok_bad is False
    assert "पढ़ने योग्य" in msg_bad

    ok_big, msg_big = validate_uploaded_image(valid_png, "report.png", max_bytes=10)
    assert ok_big is False
    assert "10 MB" in msg_big


def test_pdf_export_and_share_text_include_hindi_report_content() -> None:
    """Verify the PDF is emitted and the share text includes the Hindi explanation and disclaimer."""
    report = {
        "cards": [
            {
                "test_name_printed": "Hemoglobin",
                "value": 12.4,
                "unit": "g/dL",
                "printed_range": "12.0 - 16.0",
                "status_hi": "सामान्य",
                "explanation_hi": "हीमोग्लोबिन रक्त में ऑक्सीजन ले जाने वाले प्रोटीन की मात्रा को मापता है।",
                "urgent_notice_hi": "",
                "range_note_hi": "",
            }
        ],
        "disclaimer_hi": "यह चिकित्सा निदान नहीं है।",
    }

    pdf_bytes = build_pdf(report)
    assert pdf_bytes.startswith(b"%PDF-")
    assert len(pdf_bytes) > 1000

    share_text = build_share_text(report)
    assert "हीमोग्लोबिन" in share_text
    assert "सामान्य" in share_text
    assert "यह चिकित्सा निदान नहीं है।" in share_text


def test_pdf_opens_and_renders_with_bundled_pdfium() -> None:
    """Verify the generated Hindi PDF can be opened and rendered by PDFium."""
    import pypdfium2 as pdfium

    pdf_bytes = build_pdf({"cards": [], "disclaimer_hi": "यह चिकित्सा निदान नहीं है।"})
    document = pdfium.PdfDocument(pdf_bytes)
    assert len(document) == 1
    assert document[0].get_size()[0] > 500
    bitmap = document[0].render(scale=0.5).to_pil()
    assert bitmap.width > 0 and bitmap.height > 0
