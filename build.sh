#!/bin/sh
# Build Fawzar Turtle Smooth Regular (Latin + Tamil).
#   pip install -r requirements.txt && ./build.sh
set -e
cd "$(dirname "$0")"
mkdir -p build fonts/ttf
# 1. Latin, from the Glyphs source
fontmake -g sources/FawzarTurtleSmooth.glyphs -o ttf --keep-overlaps --keep-direction --output-path build/latin.ttf
# 2. Tamil, rebuilt from Noto Sans Tamil Bold (OFL) in the Fawzar Turtle Smooth style, then merged
python scripts/tamil.py build/latin.ttf sources/NotoSansTamil-Bold.ttf fonts/ttf/FawzarTurtleSmooth-Regular.ttf
rm -rf build
