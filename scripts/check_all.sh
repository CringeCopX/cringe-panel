#!/usr/bin/env bash
# Runs everything that needs no key and no network: unit tests, the three sample reports from the saved bot run,
# the secret scan and the state.md time check. Uses .venv/bin/python when it exists so the xai-sdk request checks run too.
set -euo pipefail
cd "$(dirname "$0")/.."
unset XAI_API_KEY
PY=python3
[ -x .venv/bin/python ] && PY=.venv/bin/python
"$PY" -m unittest discover -s tests -t . -v
TMP=$(mktemp -d)
trap 'rm -rf "$TMP"' EXIT
cp -r samples/bot-run "$TMP/bot-run"
for name in rebrand-note launch-post apology; do
  extra=""
  [ "$name" = apology ] && extra="--apology"
  "$PY" -m cringe_panel check "samples/drafts/$name.txt" --work "$TMP/bot-run/$name" $extra > "$TMP/$name.txt"
  diff -u "reports/sample-$name.txt" "$TMP/$name.txt"
  echo "sample $name: $(grep '^SUMMARY' "$TMP/$name.txt")"
done
if "$PY" -m cringe_panel check samples/drafts/launch-post.txt 2> "$TMP/nokey.txt"; then
  echo "FAIL: check ran without a key"; exit 1
fi
grep -q "Nothing was sent anywhere" "$TMP/nokey.txt" && echo "no key: check exits non-zero and sends nothing"
"$PY" scripts/secret_scan.py .
"$PY" scripts/make_state.py --check
echo "check_all: PASS"
