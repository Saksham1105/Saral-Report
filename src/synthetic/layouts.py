"""Five distinct PIL report layouts using verified open-license fonts."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from PIL import Image, ImageDraw, ImageFont


def _load_fonts(font_cfg: dict[str, str]) -> dict[str, dict[int, ImageFont.FreeTypeFont]]:
    """Load font families into a size-cached helper dictionary."""
    paths = {key: Path(val) for key, val in font_cfg.items()}
    for key, p in paths.items():
        if not p.exists():
            raise FileNotFoundError(f"Missing required open-license font '{key}': {p}")
    return {k: {} for k in paths}


class FontCache:
    """Lazy cache for PIL FreeTypeFont objects loaded from relative paths."""

    def __init__(self, font_cfg: dict[str, str]) -> None:
        self.paths = {key: Path(val) for key, val in font_cfg.items()}
        for key, path in self.paths.items():
            if not path.exists():
                raise FileNotFoundError(f"Missing required font '{key}' at {path}")
        self._cache: dict[tuple[str, int], ImageFont.FreeTypeFont] = {}

    def get(self, key: str, size: int) -> ImageFont.FreeTypeFont:
        """Return a cached FreeTypeFont for the given font key and pixel size."""
        cache_key = (key, size)
        if cache_key not in self._cache:
            self._cache[cache_key] = ImageFont.truetype(str(self.paths[key]), size)
        return self._cache[cache_key]


def _draw_footer(draw: ImageDraw.ImageDraw, width: int, height: int, font: ImageFont.FreeTypeFont, text: str) -> None:
    """Draw the required synthetic sample disclaimer footer."""
    draw.line([(40, height - 55), (width - 40, height - 55)], fill=(180, 180, 180), width=1)
    draw.text((40, height - 42), text, fill=(100, 100, 100), font=font)


def render_report(report: dict[str, Any], panel_title: str, fonts: FontCache) -> Image.Image:
    """Render a synthetic report dictionary into a PIL Image using its layout_id."""
    layout_id = report["layout_id"]
    if layout_id == "layout_a":
        return _render_layout_a(report, panel_title, fonts)
    if layout_id == "layout_b":
        return _render_layout_b(report, panel_title, fonts)
    if layout_id == "layout_c":
        return _render_layout_c(report, panel_title, fonts)
    if layout_id == "layout_d":
        return _render_layout_d(report, panel_title, fonts)
    if layout_id == "layout_e":
        return _render_layout_e(report, panel_title, fonts)
    raise ValueError(f"Unknown layout_id: {layout_id}")


def _render_layout_a(report: dict[str, Any], panel_title: str, fonts: FontCache) -> Image.Image:
    """Classic 4-column bordered table using Liberation Sans."""
    w, h = 1000, 760
    img = Image.new("RGB", (w, h), (255, 255, 255))
    d = ImageDraw.Draw(img)

    d.rectangle([(30, 25), (w - 30, 115)], outline=(30, 60, 110), width=2)
    d.text((48, 38), report["lab_name"], fill=(20, 45, 90), font=fonts.get("sans_bold", 26))
    d.text((48, 76), f"Patient: {report['patient_name']}   |   ID: {report['patient_id']}", fill=(40, 40, 40), font=fonts.get("sans_regular", 18))
    d.text((48, 132), f"Panel: {panel_title}", fill=(20, 20, 20), font=fonts.get("sans_bold", 20))

    cols = [45, 360, 520, 690, 955]
    y = 175
    d.rectangle([(cols[0], y), (cols[-1], y + 40)], fill=(230, 238, 248), outline=(90, 110, 140))
    headers = ["Test Name", "Result", "Unit", "Reference Range"]
    for idx, head in enumerate(headers):
        d.text((cols[idx] + 10, y + 10), head, fill=(20, 20, 20), font=fonts.get("sans_bold", 17))
    y += 40

    for t in report["tests"]:
        d.rectangle([(cols[0], y), (cols[-1], y + 46)], outline=(180, 185, 195))
        vals = [t["printed_name"], t["printed_value"], t["printed_unit"], t["printed_reference_range"]]
        for idx, val in enumerate(vals):
            d.text((cols[idx] + 10, y + 13), val, fill=(25, 25, 25), font=fonts.get("sans_regular", 17))
        y += 46

    _draw_footer(d, w, h, fonts.get("sans_regular", 14), report["footer_text"])
    return img


def _render_layout_b(report: dict[str, Any], panel_title: str, fonts: FontCache) -> Image.Image:
    """Teal banner header (English only) with shaded row bands."""
    w, h = 1000, 780
    img = Image.new("RGB", (w, h), (252, 252, 250))
    d = ImageDraw.Draw(img)

    d.rectangle([(0, 0), (w, 105)], fill=(25, 85, 80))
    d.text((40, 18), report["lab_name"], fill=(255, 255, 255), font=fonts.get("sans_bold", 25))
    d.text((40, 58), "Clinical Pathology & Diagnostics Report", fill=(225, 245, 240), font=fonts.get("sans_regular", 18))

    d.text((40, 122), f"Name: {report['patient_name']}   ID: {report['patient_id']}   Test: {panel_title}", fill=(30, 30, 30), font=fonts.get("sans_bold", 17))
    y = 170
    d.line([(40, y), (w - 40, y)], fill=(25, 85, 80), width=2)
    y += 10
    for txt, x in [("Investigation", 50), ("Observed", 390), ("Units", 550), ("Ref. Interval", 720)]:
        d.text((x, y), txt, fill=(25, 85, 80), font=fonts.get("sans_bold", 17))
    y += 34

    for idx, t in enumerate(report["tests"]):
        if idx % 2 == 0:
            d.rectangle([(40, y), (w - 40, y + 46)], fill=(238, 246, 244))
        d.text((50, y + 12), t["printed_name"], fill=(20, 20, 20), font=fonts.get("sans_regular", 17))
        d.text((390, y + 12), t["printed_value"], fill=(20, 20, 20), font=fonts.get("sans_bold", 17))
        d.text((550, y + 12), t["printed_unit"], fill=(40, 40, 40), font=fonts.get("sans_regular", 17))
        d.text((720, y + 12), t["printed_reference_range"], fill=(40, 40, 40), font=fonts.get("sans_regular", 17))
        y += 48

    _draw_footer(d, w, h, fonts.get("sans_regular", 14), report["footer_text"])
    return img


def _render_layout_c(report: dict[str, Any], panel_title: str, fonts: FontCache) -> Image.Image:
    """Compact monospace slip using Liberation Mono."""
    w, h = 920, 740
    img = Image.new("RGB", (w, h), (255, 255, 255))
    d = ImageDraw.Draw(img)

    y = 35
    d.text((40, y), report["lab_name"].upper(), fill=(15, 15, 15), font=fonts.get("mono_bold", 22))
    y += 34
    d.text((40, y), "-" * 72, fill=(90, 90, 90), font=fonts.get("mono_regular", 16))
    y += 26
    d.text((40, y), f"PT: {report['patient_name']} ({report['patient_id']})", fill=(20, 20, 20), font=fonts.get("mono_regular", 16))
    y += 26
    d.text((40, y), f"PANEL: {panel_title}", fill=(20, 20, 20), font=fonts.get("mono_bold", 16))
    y += 30
    d.text((40, y), "-" * 72, fill=(90, 90, 90), font=fonts.get("mono_regular", 16))
    y += 26
    d.text((40, y), f"{'TEST':<28}{'VAL':<12}{'UNIT':<14}{'REF RANGE'}", fill=(15, 15, 15), font=fonts.get("mono_bold", 16))
    y += 32

    for t in report["tests"]:
        line = f"{t['printed_name'][:26]:<28}{t['printed_value']:<12}{t['printed_unit']:<14}{t['printed_reference_range']}"
        d.text((40, y), line, fill=(25, 25, 25), font=fonts.get("mono_regular", 16))
        y += 36

    _draw_footer(d, w, h, fonts.get("mono_regular", 13), report["footer_text"])
    return img


def _render_layout_d(report: dict[str, Any], panel_title: str, fonts: FontCache) -> Image.Image:
    """Two-column summary card with Liberation Serif header and dividers."""
    w, h = 1000, 760
    img = Image.new("RGB", (w, h), (250, 249, 245))
    d = ImageDraw.Draw(img)

    d.text((45, 30), report["lab_name"], fill=(55, 30, 20), font=fonts.get("serif_bold", 28))
    d.line([(45, 72), (w - 45, 72)], fill=(120, 90, 70), width=2)
    d.text((45, 86), f"Patient Name: {report['patient_name']}", fill=(35, 35, 35), font=fonts.get("serif_regular", 18))
    d.text((540, 86), f"Report ID: {report['report_id']}  ({report['patient_id']})", fill=(35, 35, 35), font=fonts.get("serif_regular", 18))
    d.text((45, 126), panel_title, fill=(55, 30, 20), font=fonts.get("serif_bold", 20))

    y = 175
    for t in report["tests"]:
        d.rectangle([(45, y), (w - 45, y + 66)], fill=(255, 255, 255), outline=(200, 190, 180))
        d.text((62, y + 12), t["printed_name"], fill=(25, 25, 25), font=fonts.get("serif_bold", 18))
        d.text((62, y + 38), f"Ref Range: {t['printed_reference_range']} {t['printed_unit']}", fill=(80, 80, 80), font=fonts.get("sans_regular", 15))
        d.text((700, y + 20), f"{t['printed_value']} {t['printed_unit']}", fill=(20, 20, 20), font=fonts.get("sans_bold", 20))
        y += 80

    _draw_footer(d, w, h, fonts.get("serif_regular", 14), report["footer_text"])
    return img


def _render_layout_e(report: dict[str, Any], panel_title: str, fonts: FontCache) -> Image.Image:
    """Unseen test-only layout: left-aligned block with inline (Ref: ...) and flag tag."""
    w, h = 980, 760
    img = Image.new("RGB", (w, h), (255, 255, 255))
    d = ImageDraw.Draw(img)

    d.rectangle([(35, 25), (50, 105)], fill=(45, 95, 165))
    d.text((65, 30), report["lab_name"], fill=(30, 40, 60), font=fonts.get("sans_bold", 24))
    d.text((65, 65), f"Patient: {report['patient_name']} | {report['patient_id']} | {panel_title}", fill=(60, 60, 60), font=fonts.get("sans_regular", 16))
    d.line([(35, 120), (w - 35, 120)], fill=(210, 215, 225), width=2)

    y = 145
    for t in report["tests"]:
        d.text((45, y), t["printed_name"], fill=(20, 20, 20), font=fonts.get("sans_bold", 18))
        flag_txt = t["flag"].upper() if t["flag"] != "normal" else "NORMAL"
        detail = f"Result: {t['printed_value']} {t['printed_unit']}   (Ref: {t['printed_reference_range']} {t['printed_unit']})   [{flag_txt}]"
        d.text((65, y + 26), detail, fill=(45, 45, 45), font=fonts.get("mono_regular", 15))
        d.line([(45, y + 58), (w - 45, y + 58)], fill=(235, 235, 235), width=1)
        y += 70

    _draw_footer(d, w, h, fonts.get("sans_regular", 14), report["footer_text"])
    return img
