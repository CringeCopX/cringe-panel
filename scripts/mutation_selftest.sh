#!/usr/bin/env bash
# Proves scripts/mutation_check.py can fail. Works on a temporary copy; the repo is not changed.
# Case 1: an extra break that no test can catch must make it exit 1 and print NOT CAUGHT.
# Case 2: a broken test in the unchanged copy must make the control fail and the script exit 2.
# The copy keeps state.md and the local folders it lists (runs/, local/), so the control runs against the same state.md as the repo.
# Case 0 runs the unchanged copy first and must exit 0. Cases 1 and 2 edit files, so they restore each edited file's mtime
# afterwards; otherwise a stale state.md row would fail the control and hide the outcome under test.
# usage: bash scripts/mutation_selftest.sh   (exit 0 only if all three cases pass)
set -uo pipefail
cd "$(dirname "$0")/.."
PY=python3
[ -x .venv/bin/python ] && PY="$(pwd)/.venv/bin/python"
T=$(mktemp -d)
trap 'rm -rf "$T"' EXIT
copy() { rm -rf "$T/repo"; mkdir "$T/repo"; tar --exclude=.git --exclude=.venv --exclude=__pycache__ -cf - . | tar -xf - -C "$T/repo"; }
keep_time() { touch -r "$1" "$2"; }  # keep_time ORIGINAL COPY_FILE
ok=0

copy
out=$(cd "$T/repo" && "$PY" scripts/mutation_check.py); code=$?
echo "$out" | head -1
if [ $code = 0 ] && echo "$out" | grep -q "^control: unchanged copy passes the tests"; then echo "case 0 PASS: unchanged copy passes, exit 0"; else echo "case 0 FAIL: the control does not pass on an unchanged copy (exit $code)"; ok=1; fi

copy
"$PY" - "$T/repo/scripts/mutation_check.py" <<'PY'
import sys
p = sys.argv[1]; s = open(p).read()
extra = '    ("harmless edit no test can catch", "cringe_panel/risk.py", "SCORE_CAP = 10\\n", "SCORE_CAP = 10  # edited\\n", ["test_score_is_capped_at_10"]),\n'
s = s.replace("MUTATIONS = [\n", "MUTATIONS = [\n" + extra, 1)
open(p, "w").write(s)
PY
keep_time scripts/mutation_check.py "$T/repo/scripts/mutation_check.py"
out=$(cd "$T/repo" && "$PY" scripts/mutation_check.py); code=$?
echo "$out" | grep "harmless edit"
if [ $code = 1 ] && echo "$out" | grep -q "harmless edit no test can catch *NOT CAUGHT$" && echo "$out" | grep -q "^control: unchanged copy passes the tests"; then echo "case 1 PASS: uncaught break gives exit 1"; else echo "case 1 FAIL (exit $code)"; ok=1; fi

copy
sed -i 's/self.assertEqual(r\["score"\], 10)/self.assertEqual(r["score"], 11)/' "$T/repo/tests/test_panel.py"
keep_time tests/test_panel.py "$T/repo/tests/test_panel.py"
out=$(cd "$T/repo" && "$PY" scripts/mutation_check.py); code=$?
echo "$out" | head -2
if [ $code = 2 ] && echo "$out" | grep -q "^CONTROL FAILED"; then echo "case 2 PASS: failing control gives exit 2"; else echo "case 2 FAIL (exit $code)"; ok=1; fi
exit $ok
