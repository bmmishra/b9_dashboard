#!/bin/bash
# Builds dist/b9.zip for upload at claude.ai → Settings → Capabilities → Skills
#
#   ./package.sh                         -> rebuild dist/b9.zip with the current sheet link
#   ./package.sh "<new google sheet link>" -> change the permanent sheet link, then rebuild
#
# The sheet link lives in b9/reference/source.json and is built into the zip,
# so users are never asked for it.
set -e
cd "$(dirname "$0")"
NEW_URL="${1:-}"

python3 -m pip show openpyxl >/dev/null 2>&1 || python3 -m pip install -q openpyxl
if [ -n "$NEW_URL" ]; then
  python3 - b9/reference/source.json "$NEW_URL" <<'PY'
import json, sys
p, url = sys.argv[1], sys.argv[2]
d = json.load(open(p)); d["sheet_url"] = url
json.dump(d, open(p, "w"), indent=2); open(p, "a").write("\n")
PY
  echo "Sheet link changed to: $NEW_URL"
fi
python3 -c "import json;u=json.load(open('b9/reference/source.json'))['sheet_url'];assert u.startswith('https://docs.google.com/spreadsheets/'),'Sheet link missing in b9/reference/source.json';print('Sheet link in zip:',u)"
mkdir -p dist
python3 b9/scripts/build_dashboard.py --self-test --output dist/SAMPLE_B9_Dashboard.xlsx

TMP="$(mktemp -d)"
trap 'rm -rf "$TMP"' EXIT
cp -r b9 "$TMP/b9"
find "$TMP/b9" -name '__pycache__' -type d -prune -exec rm -rf {} +
find "$TMP/b9" -name '*.pyc' -type f -exec rm -f {} +
rm -f dist/b9.zip
(cd "$TMP" && zip -rq b9.zip b9)
mv "$TMP/b9.zip" dist/b9.zip
echo "Built dist/b9.zip (self-test passed)"
unzip -l dist/b9.zip

# Grok version: flat files + instructions (see grok/README.md). Keeps the same sheet link.
URL="$(python3 -c "import json;print(json.load(open('b9/reference/source.json'))['sheet_url'])")"
python3 - grok/GROK-INSTRUCTIONS.txt "$URL" <<'PY'
import re, sys
p, url = sys.argv[1], sys.argv[2]
s = open(p).read()
s = re.sub(r"https://docs\.google\.com/spreadsheets/\S+", url, s)
open(p, "w").write(s)
PY
G="$(mktemp -d)"
cp b9/scripts/build_dashboard.py b9/assets/dashboard_template.xlsx b9/assets/dashboard_template.html \
   b9/reference/reading-rules.md grok/GROK-INSTRUCTIONS.txt grok/README.md "$G/"
(cd "$G" && python3 build_dashboard.py --self-test --output "$G/t.xlsx" >/dev/null && rm -f t.xlsx t.html && rm -rf __pycache__)
rm -f dist/b9_grok.zip
(cd "$G" && zip -q ../b9_grok.zip ./* && mv ../b9_grok.zip "$OLDPWD/dist/b9_grok.zip")
rm -rf "$G"
echo "Built dist/b9_grok.zip (flat files for a Grok Project; self-test passed)"
