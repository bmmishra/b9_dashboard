#!/bin/bash
# Self-test always; real-data test if a private export is present (git-ignored).
set -e
cd "$(dirname "$0")/.."
python3 b9/scripts/build_dashboard.py --self-test
if [ -f tests/private/sheet.xlsx ]; then
  python3 b9/scripts/build_dashboard.py --xlsx tests/private/sheet.xlsx \
    --output tests/private/B9_Dashboard_test.xlsx --title "real-data test" | head -12
else
  echo "(No tests/private/sheet.xlsx - real-data test skipped. Put a File > Download > .xlsx export there to run it.)"
fi
