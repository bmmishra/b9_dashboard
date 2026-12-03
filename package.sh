#!/bin/bash
# Builds dist/b9.zip for upload at claude.ai → Settings → Capabilities → Skills
#
#   ./package.sh "https://docs.google.com/spreadsheets/d/XXXX/edit"   # bake in the database link
#   ./package.sh                                                      # no link: the skill asks for it
#
# The link is written only into the zip, never into the git repository.
set -e
cd "$(dirname "$0")"
SHEET_URL="${1:-$SHEET_URL}"

python3 -m pip show openpyxl >/dev/null 2>&1 || python3 -m pip install -q openpyxl
mkdir -p dist
python3 b9/scripts/build_dashboard.py --self-test --output dist/SAMPLE_B9_Dashboard.xlsx

TMP="$(mktemp -d)"
trap 'rm -rf "$TMP"' EXIT
cp -r b9 "$TMP/b9"
find "$TMP/b9" -name '__pycache__' -type d -prune -exec rm -rf {} +
find "$TMP/b9" -name '*.pyc' -type f -exec rm -f {} +
if [ -n "$SHEET_URL" ]; then
  python3 - "$TMP/b9/reference/source.json" "$SHEET_URL" <<'PY'
import json, sys
p, url = sys.argv[1], sys.argv[2]
d = json.load(open(p)); d["sheet_url"] = url
json.dump(d, open(p, "w"), indent=2)
PY
  echo "Database link set in the zip."
else
  echo "No database link given: the skill will ask users for it."
fi
rm -f dist/b9.zip
(cd "$TMP" && zip -rq b9.zip b9)
mv "$TMP/b9.zip" dist/b9.zip
echo "Built dist/b9.zip (self-test passed)"
unzip -l dist/b9.zip
