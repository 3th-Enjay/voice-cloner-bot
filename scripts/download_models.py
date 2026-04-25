"""
Download and install offline assets: Argos language pairs (en->es, en->uk, en->de, uk->en).

faster-whisper: model files download on first transcription (cached by the library).
Piper: place `.onnx` (+ optional `.onnx.json`) under `models/piper/` or use the external
`C:\\PIPER` install configured in `.env`.
RVC: add `.pth` / `.index` under `models/rvc/` when enabling ENABLE_RVC.
"""

from __future__ import annotations

import sys


TARGET_PAIRS = [
    ("en", "es"),
    ("en", "uk"),
    ("en", "de"),
    ("uk", "en"),
]


def main() -> None:
    try:
        import argostranslate.package as package
    except ImportError:
        print("Installing argostranslate...")
        import subprocess

        subprocess.check_call([sys.executable, "-m", "pip", "install", "argostranslate"])
        import argostranslate.package as package

    print("Updating Argos package index...")
    package.update_package_index()
    available = package.get_available_packages()

    for from_code, to_code in TARGET_PAIRS:
        match = next(
            (p for p in available if p.from_code == from_code and p.to_code == to_code),
            None,
        )
        if match is None:
            print(f"No package found for {from_code}->{to_code}, skip.")
            continue
        print(f"Installing {from_code}->{to_code}...")
        path = match.download()
        package.install_from_path(path)
        print(f"  installed from {path}")

    print("Done. Install Piper voice models manually if not present (PIPER_MODEL_* env vars).")


if __name__ == "__main__":
    main()
