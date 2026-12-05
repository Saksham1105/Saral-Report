"""Presentation-ready offline Streamlit demo for Hindi lab report explanations."""

from __future__ import annotations

import io
import logging
import os
import sys
import tempfile
from pathlib import Path
from typing import Any

# Streamlit Cloud may execute this file with only ``app/`` on sys.path. Add
# the repository root so the sibling ``src`` package and project config files
# resolve the same way they do in Docker.
PROJECT_ROOT = Path(__file__).resolve().parents[1]
PROJECT_ROOT_STR = str(PROJECT_ROOT)
if PROJECT_ROOT_STR not in sys.path:
    sys.path.insert(0, PROJECT_ROOT_STR)
os.chdir(PROJECT_ROOT)

import streamlit as st
from PIL import Image, UnidentifiedImageError

from src.pipeline import run_pipeline
from src.report_export import build_pdf, build_share_text

SAMPLES_DIR = PROJECT_ROOT / "sample data to test"
SAMPLE_FILES = sorted(path.name for path in SAMPLES_DIR.glob("syn_*.png"))
ALLOWED_IMAGE_EXTENSIONS = {".png", ".jpg", ".jpeg"}
ALLOWED_PIL_FORMATS = {"PNG", "JPEG"}
MAX_UPLOAD_BYTES = 10 * 1024 * 1024
LOGGER = logging.getLogger(__name__)

UI_TEXT: dict[str, dict[str, str]] = {
    "हिंदी": {
        "page_title": "सरल रिपोर्ट | Hindi Lab Report Simplifier",
        "language": "इंटरफ़ेस भाषा",
        "kicker": "मेडिकल रिपोर्ट, अब आसान",
        "headline": "अपनी रिपोर्ट को सरल हिंदी में समझें",
        "intro": "रिपोर्ट की इमेज अपलोड करें। ऐप उसमें मौजूद लैब जांचों को पढ़कर आसान हिंदी में समझाएगा।",
        "demo_notice": "यह BTech प्रोजेक्ट का डेमो है, चिकित्सा निदान या सलाह नहीं। केवल synthetic या anonymized रिपोर्ट इस्तेमाल करें।",
        "add_report": "अपनी रिपोर्ट जोड़ें",
        "source_label": "रिपोर्ट का स्रोत चुनें",
        "upload_mode": "इमेज अपलोड करें",
        "sample_mode": "डेमो सैंपल आज़माएं",
        "upload_label": "यहाँ इमेज छोड़ें या Browse files दबाएं",
        "upload_help": "PNG या JPG/JPEG, अधिकतम 10 MB",
        "sample_label": "Synthetic sample report",
        "sample_caption": "डेमो सैंपल (कृत्रिम रिपोर्ट)",
        "missing_samples": "डेमो सैंपल फ़ाइलें नहीं मिलीं।",
        "guide_title": "अच्छी इमेज के लिए",
        "guide_steps": "**01** साफ़ PNG/JPG रिपोर्ट चुनें  \n**02** `रिपोर्ट समझें` दबाएं  \n**03** नीचे सरल हिंदी परिणाम देखें  \n**04** PDF डाउनलोड करें या सारांश कॉपी करें",
        "photo_tip": "अच्छी रोशनी, सीधा पन्ना और पूरी रिपोर्ट फ्रेम में रखने से OCR को मदद मिलती है।",
        "first_run_tip": "पहली बार OCR मॉडल डाउनलोड हो सकता है और कुछ समय लग सकता है।",
        "optional_details": "वैकल्पिक जानकारी",
        "add_age": "उम्र जोड़ें",
        "age_years": "उम्र (वर्ष)",
        "sex": "लिंग",
        "unspecified": "नहीं बताना",
        "explain_button": "रिपोर्ट समझें",
        "choose_input": "पहले रिपोर्ट इमेज अपलोड करें या डेमो सैंपल चुनें।",
        "processing": "रिपोर्ट पढ़ी जा रही है और हिंदी में समझाई जा रही है…",
        "processing_error": "रिपोर्ट प्रोसेस नहीं हो सकी। साफ़ PNG/JPG इमेज के साथ दोबारा कोशिश करें।",
        "results_title": "आपकी सरल हिंदी रिपोर्ट",
        "filename": "फ़ाइल",
        "tests_read": "पढ़ी गई जांचें",
        "pdf_download": "सरल रिपोर्ट PDF डाउनलोड करें",
        "share_title": "साझा करने के लिए कॉपी करें",
        "share_help": "नीचे के टेक्स्ट को कॉपी करके अपने संदेश में पेस्ट करें।",
        "details": "निकाले गए तकनीकी विवरण देखें",
        "no_rows": "इस इमेज से कोई जांच पंक्ति नहीं निकली।",
        "empty_file": "यह फ़ाइल खाली है। कृपया दूसरी इमेज चुनें।",
        "wrong_extension": "कृपया PNG या JPG/JPEG इमेज चुनें।",
        "large_file": "इमेज 10 MB से बड़ी है। छोटी इमेज चुनें।",
        "bad_image": "यह पढ़ने योग्य PNG या JPG/JPEG इमेज नहीं है।",
        "sample_gallery": "डेमो के लिए synthetic रिपोर्टों के नमूने",
        "privacy_title": "गोपनीयता",
        "privacy_text": "यह स्थानीय डेमो रिपोर्ट को इसी कंप्यूटर पर प्रोसेस करता है और किसी LLM/API को नहीं भेजता। अपलोड की इमेज की अस्थायी फ़ाइल प्रोसेसिंग के बाद हटाई जाती है; परिणाम सक्रिय ऐप सत्र में रहते हैं। पहली बार OCR मॉडल फ़ाइलें डाउनलोड हो सकती हैं। केवल synthetic या anonymized रिपोर्ट इस्तेमाल करें।",
        "footer": "Developed by Tech Bros · BTech project demo",
        "step_title": "तीन आसान कदम",
        "step_upload": "रिपोर्ट जोड़ें",
        "step_check": "पढ़े गए मान जांचें",
        "step_save": "सारांश सेव या साझा करें",
        "input_label": "01 / रिपोर्ट इनपुट",
        "guide_label": "छोटी-सी मार्गदर्शिका",
        "result_label": "02 / सरल भाषा में सारांश",
    },
    "Hinglish": {
        "page_title": "Saral Report | Hindi Lab Report Simplifier",
        "language": "Interface language",
        "kicker": "Medical report, ab aasaan",
        "headline": "Apni report ko simple Hindi mein samjhein",
        "intro": "Report ki image upload karein. App lab tests ko padhkar unhe aasaan Hindi mein samjhayega.",
        "demo_notice": "Yeh BTech project ka demo hai, medical diagnosis ya salah nahi. Sirf synthetic ya anonymized report use karein.",
        "add_report": "Apni report jodein",
        "source_label": "Report ka source chunein",
        "upload_mode": "Image upload karein",
        "sample_mode": "Demo sample try karein",
        "upload_label": "Image yahan chhodein ya Browse files dabayein",
        "upload_help": "PNG ya JPG/JPEG, adhiktam 10 MB",
        "sample_label": "Synthetic sample report",
        "sample_caption": "Demo sample (synthetic report)",
        "missing_samples": "Demo sample files nahi mile.",
        "guide_title": "Image clear rakhne ke liye",
        "guide_steps": "**01** Saaf PNG/JPG report chunein  \n**02** `Report samjhein` dabayein  \n**03** Neeche simple Hindi result dekhein  \n**04** PDF download karein ya summary copy karein",
        "photo_tip": "Achchi roshni, seedha page aur poori report frame mein rakhne se OCR ko madad milti hai.",
        "first_run_tip": "Pehli baar OCR model download ho sakta hai, isliye thoda samay lag sakta hai.",
        "optional_details": "Optional details",
        "add_age": "Age add karein",
        "age_years": "Age (saal)",
        "sex": "Sex",
        "unspecified": "Nahi batana",
        "explain_button": "Report samjhein",
        "choose_input": "Pehle report image upload karein ya demo sample chunein.",
        "processing": "Report padhi ja rahi hai aur Hindi mein samjhai ja rahi hai…",
        "processing_error": "Report process nahi ho saki. Saaf PNG/JPG image ke saath dobara try karein.",
        "results_title": "Aapki simple report",
        "filename": "File",
        "tests_read": "Padhe gaye tests",
        "pdf_download": "Simple report PDF download karein",
        "share_title": "Share karne ke liye copy karein",
        "share_help": "Neeche ka text copy karke apne message mein paste karein.",
        "details": "Nikala gaya technical data dekhein",
        "no_rows": "Is image se koi test row nahi nikli.",
        "empty_file": "Yeh file khaali hai. Kripya doosri image chunein.",
        "wrong_extension": "PNG ya JPG/JPEG image chunein.",
        "large_file": "Image 10 MB se badi hai. Chhoti image chunein.",
        "bad_image": "Yeh padhne yogya PNG ya JPG/JPEG image nahi hai.",
        "sample_gallery": "Demo ke liye synthetic report samples",
        "privacy_title": "Privacy",
        "privacy_text": "Yeh local demo report ko isi computer par process karta hai aur kisi LLM/API ko nahi bhejta. Uploaded image ki temporary file processing ke baad delete hoti hai; result active app session mein rehta hai. Pehli baar OCR model files download ho sakti hain. Sirf synthetic ya anonymized report use karein.",
        "footer": "Developed by Tech Bros · BTech project demo",
        "step_title": "Teen simple steps",
        "step_upload": "Report add karein",
        "step_check": "Padhe gaye values check karein",
        "step_save": "Summary save ya share karein",
        "input_label": "01 / Report input",
        "guide_label": "Quick guide",
        "result_label": "02 / Simple-language summary",
    },
}


def _ui_text(language: str) -> dict[str, str]:
    """Return interface copy for the selected UI language; medical output stays Hindi."""
    return UI_TEXT.get(language, UI_TEXT["हिंदी"])


def validate_uploaded_image(data: bytes, filename: str, max_bytes: int = MAX_UPLOAD_BYTES) -> tuple[bool, str]:
    """Validate upload extension, byte size, and PNG/JPEG content."""
    suffix = Path(filename).suffix.lower()
    if suffix not in ALLOWED_IMAGE_EXTENSIONS:
        return False, "कृपया PNG या JPG/JPEG इमेज चुनें।"
    if not data:
        return False, "यह फ़ाइल खाली है। कृपया दूसरी इमेज चुनें।"
    if len(data) > max_bytes:
        return False, "इमेज 10 MB से बड़ी है। छोटी इमेज चुनें।"
    try:
        with Image.open(io.BytesIO(data)) as image:
            image_format = image.format
            image.verify()
    except (UnidentifiedImageError, OSError, ValueError):
        return False, "यह पढ़ने योग्य PNG या JPG/JPEG इमेज नहीं है।"
    if image_format not in ALLOWED_PIL_FORMATS:
        return False, "कृपया PNG या JPG/JPEG इमेज चुनें।"
    return True, ""


def _apply_styles(language: str) -> None:
    """Apply the calm, high-contrast clinic workspace design and responsive rules."""
    ui_font = "'Noto Sans Devanagari', 'Nirmala UI', 'Segoe UI', sans-serif" if language == "हिंदी" else "'Segoe UI', 'Nirmala UI', sans-serif"
    st.markdown(
        f"""
        <style>
        @font-face {{
          font-family: 'Noto Sans Devanagari';
          src: url('/app/static/NotoSansDevanagari.ttf') format('truetype');
          font-display: swap;
        }}
        :root {{ --ink: #20352e; --muted: #5f6e66; --accent: #17634f; --accent-dark: #104a3b; --line: #d9ded4; --paper: #f3f1eb; --panel: #fffefa; --coral: #bb644e; --ui-font: {ui_font}; }}
        html, body, [data-testid="stAppViewContainer"] {{ font-family: var(--ui-font); color: var(--ink); }}
        body, p, li, label, button, input, textarea, select {{ line-height: 1.55; }}
        .stApp {{ background: var(--paper); color: var(--ink); }}
        .block-container {{ max-width: 1240px; padding: 1.25rem 2rem 3rem; }}
        [data-testid="stHeader"] {{ background: transparent; }}
        [data-testid="stAppViewContainer"] > .main {{ background: var(--paper); }}
        .brand-lockup {{ display:flex; align-items:center; gap:.75rem; padding:.2rem 0 .65rem; }}
        .brand-stamp {{ display:flex; align-items:center; justify-content:center; width:2.45rem; height:2.45rem; border-radius:9px 9px 9px 3px; background:var(--accent); color:#fffefa; font:800 1rem/1 var(--ui-font); letter-spacing:-.04em; }}
        .brand-name {{ color:var(--ink); font-size:1.12rem; font-weight:800; letter-spacing:.08em; line-height:1.1; }}
        .brand-sub {{ color:var(--muted); font:600 .64rem/1.3 'Segoe UI',sans-serif; letter-spacing:.12em; text-transform:uppercase; margin-top:.22rem; }}
        .hero {{ background:#e8ece4; border:1px solid #d9ded4; border-radius:22px; overflow:hidden; margin:.15rem 0 1rem; }}
        .hero-grid {{ display:grid; grid-template-columns:minmax(0,1.55fr) minmax(230px,.72fr); align-items:stretch; gap:2rem; padding:clamp(1.5rem,4vw,3.1rem); }}
        .hero-kicker {{ color:var(--accent-dark); font:800 .72rem/1.4 'Segoe UI',sans-serif; letter-spacing:.16em; text-transform:uppercase; margin-bottom:.9rem; }}
        .hero h1 {{ color:var(--ink); font-size:clamp(2.15rem,4.5vw,3.7rem); line-height:1.25; margin:0; letter-spacing:-.035em; font-weight:750; overflow-wrap:anywhere; max-width:15ch; }}
        .hero p {{ color:#46574e; max-width:58ch; margin:1rem 0 0; line-height:1.75; font-size:1.04rem; }}
        .hero-aside {{ display:flex; flex-direction:column; justify-content:space-between; background:#f9f8f3; border:1px solid #d9ded4; border-radius:16px; padding:1.25rem 1.35rem; }}
        .hero-aside-label {{ color:var(--muted); font:700 .68rem/1.3 'Segoe UI',sans-serif; letter-spacing:.13em; text-transform:uppercase; }}
        .hero-step {{ display:grid; grid-template-columns:2.2rem 1fr; align-items:center; gap:.7rem; padding:.8rem 0; border-bottom:1px solid #e4e4dc; color:var(--ink); font-weight:650; }}
        .hero-step:last-child {{ border:0; padding-bottom:0; }}
        .step-number {{ color:var(--coral); font:700 .72rem/1 'Segoe UI',sans-serif; letter-spacing:.08em; }}
        .notice {{ display:flex; align-items:center; gap:.8rem; border:1px solid #e7d2c7; border-left:4px solid var(--coral); border-radius:10px; background:#fbf4ef; padding:.8rem 1rem; margin:.85rem 0 1.5rem; color:#503b33; font-size:.9rem; }}
        .notice-tag {{ flex:0 0 auto; color:#844633; font:800 .67rem/1.2 'Segoe UI',sans-serif; letter-spacing:.12em; }}
        .section-label {{ color:var(--accent-dark); font:800 .69rem/1.4 'Segoe UI',sans-serif; letter-spacing:.13em; text-transform:uppercase; }}
        [data-testid="stVerticalBlockBorderWrapper"] {{ background:var(--panel); border-color:var(--line); border-radius:16px; }}
        div[data-testid="stFileUploader"] section {{ border:1px dashed #92a69b; border-radius:13px; background:#f8faf7; min-height:8.2rem; }}
        div[data-testid="stFileUploader"] section, div[data-testid="stFileUploader"] section p, div[data-testid="stFileUploader"] section small {{ color:#263e34 !important; }}
        div[data-testid="stFileUploader"] section span {{ color:#586b60 !important; }}
        div[data-testid="stFileUploader"] section button {{ background:var(--accent) !important; border:1px solid var(--accent) !important; color:#ffffff !important; min-height:2.65rem; border-radius:8px; }}
        div[data-testid="stFileUploader"] section button p, div[data-testid="stFileUploader"] section button span {{ color: #ffffff !important; }}
        div.stButton > button[kind="primary"] {{ background:var(--accent); border:0; border-radius:9px; color:#fff; font-weight:750; min-height:3rem; letter-spacing:.01em; transition:background .18s ease, transform .18s ease; }}
        div.stButton > button[kind="primary"]:hover {{ background:var(--accent-dark); border:0; transform:translateY(-1px); }}
        div[data-testid="stDownloadButton"] button {{ background:#fffefa !important; border-radius:9px; border:1px solid #96aa9f; color:var(--accent-dark) !important; font-weight:750; min-height:2.8rem; }}
        div[data-testid="stDownloadButton"] button p {{ color:var(--accent-dark) !important; }}
        [data-testid="stMetric"] {{ background:#f7f7f1; border:1px solid var(--line); border-radius:12px; padding:.8rem 1rem; }}
        [data-testid="stAlert"] {{ border-radius:11px; }}
        [data-testid="stWidgetLabel"] p, [data-testid="stMarkdownContainer"] p, [data-testid="stMarkdownContainer"] li {{ color:var(--ink); }}
        [data-testid="stImage"] img {{ border:1px solid #dce1d9; border-radius:11px; background:#f5f5ef; }}
        [data-testid="stImage"] figcaption {{ color:var(--muted); font-size:.75rem; }}
        h2, h3 {{ color:var(--ink); line-height:1.42; letter-spacing:-.015em; }}
        div[role="radiogroup"] {{ gap:.45rem; }}
        div[role="radiogroup"] label {{ background:#f6f7f2; border:1px solid #d9ded4; border-radius:9px; padding:.35rem .65rem; }}
        :focus-visible {{ outline:3px solid #d17c61 !important; outline-offset:2px !important; }}
        @media (max-width: 760px) {{
          .block-container {{ padding:1rem 1rem 2.2rem; }}
          .hero-grid {{ grid-template-columns:1fr; gap:1.2rem; padding:1.35rem; }}
          .hero {{ border-radius:16px; }}
          .hero h1 {{ font-size:clamp(2rem,9vw,2.7rem); max-width:17ch; }}
          .hero-aside {{ padding:1rem 1.15rem; }}
          .notice {{ align-items:flex-start; }}
          .brand-sub {{ letter-spacing:.08em; }}
        }}
        @media (prefers-reduced-motion: reduce) {{ *, *::before, *::after {{ scroll-behavior:auto !important; transition:none !important; animation:none !important; }} }}
        </style>
        """,
        unsafe_allow_html=True,
    )


def _render_cards(report: dict[str, Any]) -> None:
    """Render Hindi explanation cards with clear uncertainty messaging."""
    cards = report.get("cards", [])
    if not cards:
        st.warning(
            "सत्यापन आवश्यक: इस इमेज से जांच के परिणाम नहीं पढ़े जा सके। कृपया साफ़ इमेज अपलोड करें या मूल रिपोर्ट देखें।"
        )
        return
    if any(card.get("status") == "needs_verification" for card in cards):
        st.warning("कुछ मान अस्पष्ट हैं। उन्हें मूल रिपोर्ट से मिलाकर जांचें।")
    for index, card in enumerate(cards, start=1):
        with st.container(border=True):
            heading_col, status_col = st.columns([3.3, 1], vertical_alignment="center")
            with heading_col:
                st.caption(f"{index:02d}  ·  {card.get('unit') or 'LAB RESULT'}")
                st.markdown(f"### {card['test_name_printed']}")
            with status_col:
                status = card["status"]
                if status in ("critical_low", "critical_high"):
                    st.error(card["status_hi"])
                elif status in ("needs_verification", "high", "low"):
                    st.warning(card["status_hi"])
                else:
                    st.success(card["status_hi"])
            value_col, range_col = st.columns(2)
            with value_col:
                st.caption("रिपोर्ट में मान")
                st.markdown(f"**{card['value']} {card.get('unit') or ''}**")
            with range_col:
                st.caption("रिपोर्ट पर छपी सीमा")
                st.markdown(f"**{card.get('printed_range') or 'उपलब्ध नहीं'}**")
            if card.get("explanation_hi"):
                st.write(card["explanation_hi"])
            if card.get("urgent_notice_hi"):
                st.error(card["urgent_notice_hi"])
            if card.get("range_note_hi"):
                st.caption(card["range_note_hi"])
    st.caption(report.get("disclaimer_hi", ""))


def _run_image(image_bytes: bytes, filename: str, age: int | None, sex: str | None) -> dict[str, Any]:
    """Run the offline pipeline against a temporary local image and always remove it."""
    suffix = Path(filename).suffix.lower()
    temp_path: Path | None = None
    try:
        with tempfile.NamedTemporaryFile(delete=False, suffix=suffix) as temp_file:
            temp_file.write(image_bytes)
            temp_path = Path(temp_file.name)
        return run_pipeline(temp_path, age=age, sex=sex, table="cited", mode="templates")
    finally:
        if temp_path is not None:
            temp_path.unlink(missing_ok=True)


def main() -> None:
    """Run the Hindi report demo with a selectable Hindi or Hinglish interface."""
    st.set_page_config(page_title="Saral Report | Hindi Lab Report Simplifier", layout="wide")
    brand_col, language_col = st.columns([4, 1.15], vertical_alignment="center")
    with brand_col:
        st.markdown(
            '<div class="brand-lockup"><div class="brand-stamp">SR</div><div><div class="brand-name">SARAL REPORT</div><div class="brand-sub">Medical report, made understandable</div></div></div>',
            unsafe_allow_html=True,
        )
    with language_col:
        language = st.selectbox(_ui_text(st.session_state.get("interface_language", "हिंदी"))["language"], ["हिंदी", "Hinglish"], key="interface_language")
    ui = _ui_text(language)
    _apply_styles(language)
    st.markdown(
        f"""
        <section class="hero">
          <div class="hero-grid">
            <div>
              <div class="hero-kicker">{ui['kicker']}</div>
              <h1>{ui['headline']}</h1>
              <p>{ui['intro']}</p>
            </div>
            <aside class="hero-aside" aria-label="Demo steps">
              <div class="hero-aside-label">{ui['step_title']}</div>
              <div>
                <div class="hero-step"><span class="step-number">01</span><span>{ui['step_upload']}</span></div>
                <div class="hero-step"><span class="step-number">02</span><span>{ui['step_check']}</span></div>
                <div class="hero-step"><span class="step-number">03</span><span>{ui['step_save']}</span></div>
              </div>
            </aside>
          </div>
        </section>
        """,
        unsafe_allow_html=True,
    )
    st.markdown(f'<div class="notice"><span class="notice-tag">DEMO</span><span>{ui["demo_notice"]}</span></div>', unsafe_allow_html=True)

    upload_col, guide_col = st.columns([1.45, 1], gap="large")
    with upload_col:
        with st.container(border=True):
            st.markdown(f'<div class="section-label">{ui["input_label"]}</div>', unsafe_allow_html=True)
            st.markdown(f"### {ui['add_report']}")
            source_mode = st.radio(
                ui["source_label"],
                ["upload", "sample"],
                format_func=lambda choice: ui["upload_mode"] if choice == "upload" else ui["sample_mode"],
                horizontal=True,
                label_visibility="collapsed",
                key="report_source",
            )
            upload_bytes: bytes | None = None
            upload_name = ""
            if source_mode == "upload":
                uploaded_file = st.file_uploader(ui["upload_label"], type=["png", "jpg", "jpeg"], help=ui["upload_help"])
                if uploaded_file is not None:
                    upload_bytes = uploaded_file.getvalue()
                    upload_name = uploaded_file.name
                    st.image(upload_bytes, caption=upload_name, width="stretch")
            else:
                available = [name for name in SAMPLE_FILES if (SAMPLES_DIR / name).exists()]
                if available:
                    selected = st.selectbox(ui["sample_label"], available)
                    sample_path = SAMPLES_DIR / selected
                    upload_bytes = sample_path.read_bytes()
                    upload_name = selected
                    st.image(upload_bytes, caption=ui["sample_caption"], width="stretch")
                    st.markdown(f"**{ui['sample_gallery']}**")
                    gallery_files = available[:5]
                    gallery_cols = st.columns(5)
                    for gallery_col, gallery_name in zip(gallery_cols, gallery_files):
                        with gallery_col:
                            st.image((SAMPLES_DIR / gallery_name).read_bytes(), caption=gallery_name.replace("syn_", "#"), width="stretch")
                else:
                    st.error(ui["missing_samples"])

    with guide_col:
        with st.container(border=True):
            st.markdown(f'<div class="section-label">{ui["guide_label"]}</div>', unsafe_allow_html=True)
            st.markdown(f"### {ui['guide_title']}")
            st.caption(ui["photo_tip"])
            st.caption(ui["first_run_tip"])

    with st.expander(ui["optional_details"], expanded=False):
        age_col, sex_col = st.columns(2)
        with age_col:
            use_age = st.checkbox(ui["add_age"])
            age = st.number_input(ui["age_years"], min_value=0, max_value=120, value=35, disabled=not use_age)
        with sex_col:
            sex_choice = st.selectbox(ui["sex"], [ui["unspecified"], "M", "F"])
    age_arg = int(age) if use_age else None
    sex_arg = sex_choice if sex_choice != ui["unspecified"] else None

    if st.button(ui["explain_button"], type="primary", width="stretch"):
        if upload_bytes is None:
            st.error(ui["choose_input"])
        else:
            valid, error_message = validate_uploaded_image(upload_bytes, upload_name)
            if not valid:
                    error_copy = {
                        "कृपया PNG या JPG/JPEG इमेज चुनें।": ui["wrong_extension"],
                        "यह फ़ाइल खाली है। कृपया दूसरी इमेज चुनें।": ui["empty_file"],
                        "इमेज 10 MB से बड़ी है। छोटी इमेज चुनें।": ui["large_file"],
                        "यह पढ़ने योग्य PNG या JPG/JPEG इमेज नहीं है।": ui["bad_image"],
                    }
                    st.error(error_copy.get(error_message, error_message))
            else:
                try:
                    with st.spinner(ui["processing"]):
                        st.session_state["last_result"] = _run_image(upload_bytes, upload_name, age_arg, sex_arg)
                        st.session_state["last_filename"] = upload_name
                except Exception:
                    LOGGER.exception("Report processing failed in the offline pipeline")
                    st.error(ui["processing_error"])
                    st.session_state.pop("last_result", None)

    result = st.session_state.get("last_result")
    if result:
        st.divider()
        st.markdown(f'<div class="section-label">{ui["result_label"]}</div>', unsafe_allow_html=True)
        st.markdown(f"## {ui['results_title']}")
        summary_col, status_col = st.columns([3, 1])
        with summary_col:
            st.caption(f"{ui['filename']}: {st.session_state.get('last_filename', 'report')}")
        with status_col:
            st.metric(ui["tests_read"], len(result.get("report", {}).get("cards", [])))
        _render_cards(result["report"])

        export_col, share_col = st.columns([1, 1])
        pdf_bytes = build_pdf(result["report"])
        with export_col:
            st.download_button(
                ui["pdf_download"],
                data=pdf_bytes,
                file_name="saral-hindi-report.pdf",
                mime="application/pdf",
                width="stretch",
            )
        with share_col:
            st.markdown(f"**{ui['share_title']}**")
            st.caption(ui["share_help"])
        st.code(build_share_text(result["report"]), language=None, wrap_lines=True)
        with st.expander(ui["details"]):
            if result.get("extracted_table"):
                st.dataframe(result["extracted_table"], width="stretch", hide_index=True)
            else:
                st.info(ui["no_rows"])

    st.divider()
    with st.expander(ui["privacy_title"]):
        st.write(ui["privacy_text"])
    st.caption(ui["footer"])


if __name__ == "__main__":
    main()
