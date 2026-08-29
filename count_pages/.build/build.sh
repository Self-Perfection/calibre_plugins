#!/usr/bin/env bash
#
# Build (and optionally install) the Count Pages plugin zip on Linux/macOS.
# The upstream .build/build.cmd is Windows-only; this is the same sequence.
#
#   ./.build/build.sh            build 'Count Pages.zip' in the plugin folder
#   ./.build/build.sh --install  build, then add it to calibre
#
set -euo pipefail

PLUGIN_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
REPO_DIR="$(dirname "$PLUGIN_DIR")"
cd "$PLUGIN_DIR"

# Compile translations if calibre is on PATH; without them the UI is English.
if [ -d translations ] && command -v calibre-debug >/dev/null 2>&1; then
    echo "Compiling translations..."
    ( cd translations
      export PYTHONIOENCODING=UTF-8
      for po in *.po; do
          [ -e "$po" ] || continue
          calibre-debug -c "from calibre.translations.msgfmt import main; main()" "${po%.po}"
      done )
else
    echo "Skipping translations (no calibre-debug on PATH, or no translations folder)"
fi

# The common_*.py helpers live one level up and are copied in for the zip only.
echo "Copying common files for zip"
cp "$REPO_DIR"/common/common_*.py .
trap 'rm -f "$PLUGIN_DIR"/common_*.py' EXIT

python3 "$REPO_DIR/common/build.py"

rm -f common_*.py
trap - EXIT
rm -rf __pycache__ nltk_lite/__pycache__

# Derive the zip name the same way common/build.py does, from the plugin name
# in __init__.py -- it is not a fixed string (this fork renames the plugin).
ZIP_NAME="$(python3 -c "import re,io; print(re.findall(r\"\\s+name\\s*=\\s*'([^']*)'\", io.open('__init__.py', encoding='utf-8').read())[0] + '.zip')")"
ZIP="$PLUGIN_DIR/$ZIP_NAME"
if [ ! -f "$ZIP" ]; then
    echo "ERROR: expected $ZIP to have been built" >&2
    exit 1
fi
echo "Built: $ZIP"

if [ "${1:-}" = "--install" ]; then
    if ! command -v calibre-customize >/dev/null 2>&1; then
        echo "ERROR: calibre-customize not found on PATH" >&2
        exit 1
    fi
    echo "Installing into calibre..."
    calibre-customize -a "$ZIP"
    echo "Done. Restart calibre for the change to take effect."
fi
