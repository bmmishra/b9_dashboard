#!/bin/bash
# Builds dist/b9.zip for upload at claude.ai → Settings → Capabilities → Skills
#
#   ./package.sh                         -> dist/b9.zip (no link; committed to git)
#   ./package.sh "<google sheet link>"   -> also dist/private/b9-with-link.zip (git-ignored)
#
# The sheet link never goes into git: this repository is public.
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

# 1) dist/b9.zip - NO sheet link (safe to commit; the skill asks users for the link)
rm -f dist/b9.zip
(cd "$TMP" && zip -rq b9.zip b9)
mv "$TMP/b9.zip" dist/b9.zip
echo "Built dist/b9.zip (no link inside - safe for the public repo)"

# 2) dist/private/b9-with-link.zip - link built in (git-ignored, share privately)
if [ -n "$SHEET_URL" ]; then
  python3 - "$TMP/b9/reference/source.json" "$SHEET_URL" <<'PY'
import json, sys
p, url = sys.argv[1], sys.argv[2]
d = json.load(open(p)); d["sheet_url"] = url
json.dump(d, open(p, "w"), indent=2)
PY
  mkdir -p dist/private
  rm -f dist/private/b9-with-link.zip
  (cd "$TMP" && zip -rq b9-with-link.zip b9)
  mv "$TMP/b9-with-link.zip" dist/private/b9-with-link.zip
  echo "Built dist/private/b9-with-link.zip (sheet link inside - do NOT commit)"
fi
echo "Self-test passed."
unzip -l dist/b9.zip
