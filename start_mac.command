#!/bin/bash
cd "$(dirname "$0")"
echo "Installing (first time only takes a few minutes)..."
python3 -m pip install -r requirements.txt --quiet
echo "Starting Zipcart sandbox. Your browser will open. Close this window to stop it."
python3 -m streamlit run app.py
