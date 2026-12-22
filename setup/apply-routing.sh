#!/bin/sh
set -eu
SRC="$(cd "$(dirname "$0")" && pwd)"
python3 -I "$SRC/add_routing.py"
sh "$SRC/update-gemini-models.sh"
