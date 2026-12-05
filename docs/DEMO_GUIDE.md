# Demo Guide

The demo uploads a lab report image, runs local OCR and the existing rules pipeline, then shows a plain-Hindi explanation. In templates mode it does not send the report to an LLM or explanation API. The first uncached OCR run may need internet access to download OCR model files. The upload temporary file is removed after processing; results remain in the active app session.

Use only synthetic or anonymized report images. The app is an explanation aid, not a diagnostic tool. Its Hindi text and clinical reference values remain draft/unreviewed.

## Start on Windows

```powershell
venv\Scripts\streamlit.exe run app\streamlit_app.py
```

Open `http://localhost:8501`.

## Start with Docker

```powershell
docker build -t medical-report-simplifier-demo .
docker run --rm -p 127.0.0.1:8501:8501 medical-report-simplifier-demo
```

Open `http://localhost:8501`. The Docker image packages the demo and its pinned dependencies. The first OCR run may download model files inside the container.

## Examiner walkthrough

1. Choose **डेमो सैंपल आज़माएं** for one of the 10 generated examples in `sample data to test/`, or **इमेज अपलोड करें** to pick a PNG/JPG/JPEG report image up to 10 MB. The sample panel shows five preview images from different lab panels.
2. For an upload, click **Browse files** or drop the image in the upload area. Keep the page straight, well lit, and fully inside the frame.
3. Click **रिपोर्ट समझें** and wait for OCR and Hindi explanation generation.
4. Review the Hindi cards. Any uncertain value is marked **सत्यापन आवश्यक** so it can be checked against the original image.
5. Click **सरल रिपोर्ट PDF डाउनलोड करें** to save a PDF, or copy the Hindi text from the share box and paste it into a message or email.
6. Expand **निकाले गए तकनीकी विवरण देखें** if you want to show the parser output table.

## Sample reports and known behavior

- `sample data to test/syn_0001.png` through `syn_0010.png`: separate synthetic demo examples with JSON sidecars and a SHA-256 manifest. These are separate from the frozen research evaluation set.
- `docs/samples/sample_layout_e_syn_0031.png`: an unseen synthetic layout. The frozen parser did not extract this layout reliably in Phase 2; use it to show the documented limitation.

Arbitrary real-world layouts may not parse correctly. Do not present the demo as clinically accurate or claim that every report will work. If OCR is uncertain, compare the output to the original report. Use synthetic reports for public demos; changing a name to “Patient A” alone does not anonymize a real report.

## Local CLI alternative

```powershell
venv\Scripts\python.exe -m src.pipeline --image docs\samples\sample_normal_syn_0001.png --age 35 --sex M --table cited --mode templates
```
