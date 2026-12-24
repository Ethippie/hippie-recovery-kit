#!/bin/sh
cd "$(dirname "$0")" || exit 1
python3 app.py || { echo "Check Python 3.10+ and port 8765"; read -r answer; }
