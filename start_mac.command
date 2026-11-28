#!/bin/bash
# Double-click to start the Zipcart sandbox on a Mac.
# First time: if macOS blocks it, see "Mac: first run" in RUN_LOCALLY.md.
cd "$(dirname "$0")" || exit 1

fail() { echo; echo "PROBLEM: $1"; echo; read -r -p "Press Enter to close this window..." _; exit 1; }

if ! command -v python3 >/dev/null 2>&1 || ! python3 -c "import sys" >/dev/null 2>&1; then
  fail "Python 3 is not installed. Install it from https://www.python.org/downloads/ (macOS installer), then double-click this file again."
fi
python3 -c "import sys; sys.exit(0 if sys.version_info >= (3, 9) else 1)" || fail "Python is too old. Install the latest from https://www.python.org/downloads/"

# A private Python environment inside this folder (avoids 'externally-managed-environment' errors)
if [ ! -x ".venv/bin/python" ]; then
  echo "First run: setting up (takes a few minutes)..."
  python3 -m venv .venv || fail "Could not create the Python environment (.venv)."
fi
PY=".venv/bin/python"
echo "Checking packages..."
"$PY" -m pip install --upgrade pip --quiet >/dev/null 2>&1
"$PY" -m pip install -r requirements.txt --quiet || fail "Package install failed (check your internet connection, then try again)."

echo "Starting Zipcart sandbox. Your browser will open at http://localhost:8501"
echo "Keep this window open while you use the app. Close it to stop."
"$PY" -m streamlit run app.py || fail "The app stopped with an error (see the lines above)."
