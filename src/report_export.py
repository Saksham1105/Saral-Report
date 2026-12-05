"""Create downloadable Hindi PDF and plain-text share summaries."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from fpdf import FPDF

FONT_PATH = Path("app/static/NotoSansDevanagari.ttf")
LATIN_FONT_PATH = Path("app/static/LiberationSans-Regular.ttf")


def build_share_text(report: dict[str, Any]) -> str:
    """Return a compact text version of the generated report for copying/sharing."""
    lines = ["सरल हिंदी लैब रिपोर्ट", ""]
    for card in report.get("cards", []):
        value = card.get("value")
        value_text = "पढ़ा नहीं जा सका" if value is None else str(value)
        unit = str(card.get("unit") or "").strip()
        lines.extend(
            [
                str(card.get("test_name_printed") or "जांच"),
                f"मान: {value_text} {unit}".strip(),
                f"रिपोर्ट पर छपी सीमा: {card.get('printed_range') or 'उपलब्ध नहीं'}",
                f"स्थिति: {card.get('status_hi', 'सत्यापन आवश्यक')}",
                str(card.get("explanation_hi") or ""),
            ]
        )
        if card.get("urgent_notice_hi"):
            lines.append(str(card["urgent_notice_hi"]))
        if card.get("range_note_hi"):
            lines.append(str(card["range_note_hi"]))
        lines.append("")
    lines.append(str(report.get("disclaimer_hi") or "यह केवल समझने में सहायता है, चिकित्सा निदान नहीं।"))
    return "\n".join(lines).strip()


def build_pdf(report: dict[str, Any], font_path: Path = FONT_PATH) -> bytes:
    """Build a Hindi PDF with an embedded Noto font and shaped Devanagari text."""
    if not font_path.is_file() or not LATIN_FONT_PATH.is_file():
        raise FileNotFoundError("PDF export fonts are missing from app/static.")

    pdf = FPDF(format="A4", unit="mm")
    pdf.set_auto_page_break(auto=True, margin=17)
    pdf.add_page()
    pdf.add_font(family="Liberation", fname=str(LATIN_FONT_PATH))
    pdf.add_font(family="Noto", fname=str(font_path))
    pdf.set_text_color(20, 43, 50)

    def write_line(target: Any, text: str, size: int, family: str = "Noto", height: float = 7) -> None:
        """Write a single-script line using a font with the required glyph coverage."""
        target.set_font(family, size=size)
        if family == "Noto":
            target.set_text_shaping(use_shaping_engine=True, direction="ltr", script="deva", language="hin")
        else:
            target.set_text_shaping(use_shaping_engine=False)
        target.set_x(target.l_margin)
        target.multi_cell(0, height, text)

    write_line(pdf, "सरल हिंदी लैब रिपोर्ट", size=19, height=11)
    pdf.set_draw_color(8, 127, 114)
    pdf.set_line_width(0.8)
    pdf.line(10, pdf.get_y() + 1, 200, pdf.get_y() + 1)
    pdf.ln(7)

    cards = report.get("cards", [])
    if not cards:
        write_line(pdf, "सत्यापन आवश्यक: इस इमेज से जांच के परिणाम नहीं पढ़े जा सके।", size=12, height=8)
        write_line(pdf, "कृपया मूल रिपोर्ट देखें।", size=12, height=8)
    for card in cards:
        with pdf.unbreakable() as section:
            test_name = str(card.get("test_name_printed") or "जांच")
            name_family = "Noto" if any("\u0900" <= char <= "\u097f" for char in test_name) else "Liberation"
            write_line(section, test_name, size=14, family=name_family, height=8)
            write_line(section, "रिपोर्ट में पढ़ा गया मान:", size=10)
            value = card.get("value")
            value_text = "पढ़ा नहीं जा सका" if value is None else str(value)
            if value is None:
                write_line(section, value_text, size=10)
            else:
                write_line(section, f"{value_text} {card.get('unit') or ''}".strip(), size=10, family="Liberation")
            write_line(section, "स्थिति:", size=10)
            write_line(section, str(card.get("status_hi") or "सत्यापन आवश्यक"), size=10)
            printed_range = str(card.get("printed_range") or "रिपोर्ट में उपलब्ध नहीं")
            write_line(section, "रिपोर्ट पर छपी संदर्भ सीमा:", size=10)
            range_family = "Noto" if any("\u0900" <= char <= "\u097f" for char in printed_range) else "Liberation"
            write_line(section, printed_range, size=10, family=range_family)
            if card.get("explanation_hi"):
                write_line(section, str(card["explanation_hi"]), size=11)
            for key in ("urgent_notice_hi", "range_note_hi"):
                if card.get(key):
                    write_line(section, str(card[key]), size=10)
            section.ln(4)

    pdf.ln(2)
    pdf.set_draw_color(210, 225, 220)
    pdf.line(10, pdf.get_y(), 200, pdf.get_y())
    pdf.ln(5)
    write_line(
        pdf,
        str(report.get("disclaimer_hi") or "यह केवल समझने में सहायता है, चिकित्सा निदान नहीं।"),
        size=9,
        height=6,
    )
    return bytes(pdf.output())
