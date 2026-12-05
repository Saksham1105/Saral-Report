# Synthetic upload samples

This folder contains 10 generated lab report images for demonstrating and manually trying the project. Each PNG has a JSON ground-truth sidecar and is indexed in `manifest.json`.

- All reports and people are fictional; the images are not copied from real patient records.
- The pack covers the supported CBC, lipid, thyroid, LFT, KFT, and blood-sugar panels.
- These are development/demo inputs, not training results or clinical evidence. The generator marks their ranges as synthetic.
- They do not modify the original 50-report dev/test dataset or the frozen Phase 2 final evaluation.
- Use only these synthetic files for the examiner demo. Outputs can still contain OCR mistakes and must not be treated as medical advice.

To try one, launch the Streamlit app, select **Demo sample**, choose a `syn_*.png`, then click **Report samjhein / रिपोर्ट समझें**.
