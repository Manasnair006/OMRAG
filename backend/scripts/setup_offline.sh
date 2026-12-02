#!/usr/bin/env bash
# Usage:  ./scripts/setup_offline.sh prepare   (ONLINE machine: downloads wheels into ./wheelhouse)
#         ./scripts/setup_offline.sh install   (OFFLINE machine: venv + install from wheelhouse + checks)
set -euo pipefail
cd "$(dirname "$0")/.."
case "${1:-install}" in
  prepare)
    python3 -m pip download -r requirements.txt -d wheelhouse
    echo "Wheelhouse ready. Also download the models (see README) and copy backend/ + wheelhouse/ + models_store/ to the offline PC." ;;
  install)
    python3 -m venv .venv && source .venv/bin/activate
    pip install --no-index --find-links wheelhouse -r requirements.txt
    [ -f .env ] || cp .env.example .env
    mkdir -p data models_store
    ok=1
    for p in "models_store/bge-small-en-v1.5" "models_store/faster-whisper-base" "models_store/clip-vit-b-32.pt"; do
      [ -e "$p" ] && echo "OK      $p" || { echo "MISSING $p"; ok=0; }
    done
    command -v ffmpeg >/dev/null && echo "OK      ffmpeg" || { echo "MISSING ffmpeg (needed for audio)"; ok=0; }
    command -v tesseract >/dev/null && echo "OK      tesseract (optional)" || echo "note    tesseract not found (optional OCR fallback)"
    [ "$ok" = 1 ] && echo "Setup complete. Run: source .venv/bin/activate && python -m app.run" || echo "Setup finished with missing items above." ;;
  *) echo "usage: $0 prepare|install"; exit 1 ;;
esac
