#!/usr/bin/env python3
"""Proves the negative tests bite.

1. Control: an unchanged copy of the repo must pass the tests. If it does not, the script stops with exit 2,
   because a mutation that "fails" on a copy that already fails proves nothing.
2. Each mutation breaks one thing in a fresh temporary copy. It counts as caught only when the test run fails
   AND at least one of the tests named for that mutation is among the failed tests.
Usage: python3 scripts/mutation_check.py   (exit 0 only if the control passes and every break is caught by its own test)"""
import os
import re
import shutil
import subprocess
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
# Local folders (runs/, local/, handoffs/, state.md) are copied too, because state.md time rows can point at them.
IGNORE = shutil.ignore_patterns(".venv", ".git", "__pycache__")

# (name, file, text to find, replacement, intended tests: the mutation counts only if one of these fails)
MUTATIONS = [
    ("draft lock lets a fake quote through", "cringe_panel/draftlock.py", "    if q not in normalize(text):\n", "    if False:\n",
     ["test_fabricated_quote_is_rejected", "test_attack_with_a_fake_quote_is_dropped"]),
    ("quote match ignores capital letters", "cringe_panel/quotelock.py", '.translate(_QUOTE_MAP)).strip()', '.translate(_QUOTE_MAP)).strip().casefold()',
     ["test_changed_capital_letters_fail"]),
    ("the model sets the score", "cringe_panel/panel.py", '        "score": risk.score(accepted),', '        "score": reply["raw"].get("risk_score", risk.score(accepted)),',
     ["test_a_score_from_the_model_is_ignored"]),
    ("score cap removed", "cringe_panel/risk.py", "    return min(SCORE_CAP, sum(a[\"severity\"] for a in accepted_attacks))", "    return sum(a[\"severity\"] for a in accepted_attacks)",
     ["test_score_is_capped_at_10"]),
    ("dropped attacks counted in the score", "cringe_panel/panel.py", '            dropped.append({"role": a["role"], "quote": a["quote"], "reason": reason})\n            continue',
     '            dropped.append({"role": a["role"], "quote": a["quote"], "reason": reason})\n            accepted.append(a)\n            continue',
     ["test_dropped_attacks_add_nothing_to_the_score", "test_attack_with_a_fake_quote_is_dropped"]),
    ("more than 3 attacks per role kept", "cringe_panel/panel.py", "if per_role[a[\"role\"]] > MAX_ATTACKS_PER_ROLE:", "if False:",
     ["test_fourth_attack_for_a_role_is_dropped"]),
    ("apology marker accepted without a quote", "cringe_panel/panel.py", "        ok, reason = check_text(m[\"quote\"], text)\n", "        ok, reason = True, \"\"\n",
     ["test_present_marker_needs_a_quote", "test_present_marker_with_a_fake_quote_is_absent"]),
    ("a second rewrite is panelled", "cringe_panel/grok_client.py", "    return r1, client.panel(rewrite.strip(), apology, False).text",
     "    r2 = client.panel(rewrite.strip(), apology, True).text\n    second = parse_reply(r2)[\"rewrite\"]\n    return r1, (client.panel(second, apology, False).text if second.strip() else r2)",
     ["test_the_panel_stops_after_one_rewrite"]),
    ("bot mode ignores a changed draft", "cringe_panel/botmode.py", 'if sha256_text(draft) != meta.get("draft_sha256"):', "if False:",
     ["test_a_changed_draft_is_refused"]),
    ("report loses its first line", "cringe_panel/report.py", "    lines = [FIRST_LINE,\n", "    lines = [\n",
     ["test_report_first_line_says_it_is_an_automated_critique"]),
    ("API path runs without a key", "cringe_panel/grok_client.py", "        if not key:\n            raise MissingKeyError(", "        if False:\n            raise MissingKeyError(",
     ["test_the_client_refuses_before_loading_anything_without_a_key", "test_without_a_key_check_exits_2_and_sends_nothing"]),
    ("state.md has a stale time row", "state.md", None, None,
     ["test_this_repos_state_md_matches_stat_when_it_exists"]),
]


def run_tests(folder):
    env = {k: v for k, v in os.environ.items() if k != "XAI_API_KEY"}
    r = subprocess.run([sys.executable, "-m", "unittest", "discover", "-s", "tests", "-t", "."], cwd=folder, env=env, capture_output=True, text=True)
    failed = set(re.findall(r"^(?:FAIL|ERROR): (\S+)", r.stderr, re.M))
    return r.returncode, failed, r.stderr


def fresh_copy(d):
    folder = os.path.join(d, "repo")
    shutil.copytree(ROOT, folder, ignore=IGNORE)
    st = os.path.join(ROOT, "state.md")
    if os.path.isfile(st):  # state.md rows point at files in the copy; keep their times so the control passes
        for root, _, files in os.walk(folder):
            for f in files:
                src = os.path.join(ROOT, os.path.relpath(os.path.join(root, f), folder))
                if os.path.exists(src):
                    s = os.stat(src)
                    os.utime(os.path.join(root, f), (s.st_atime, s.st_mtime))
    return folder


def control():
    with tempfile.TemporaryDirectory() as d:
        code, failed, err = run_tests(fresh_copy(d))
    if code != 0:
        print("CONTROL FAILED: an unchanged copy does not pass the tests (exit %d). Mutations prove nothing until this is fixed." % code)
        for t in sorted(failed):
            print("  failing test: " + t)
        return False
    print("control: unchanged copy passes the tests")
    return True


def main():
    if not control():
        return 2
    bad = 0
    for name, path, old, new, intended in MUTATIONS:
        with tempfile.TemporaryDirectory() as d:
            folder = fresh_copy(d)
            p = os.path.join(folder, path)
            if old is None:  # state.md is a local file: make its first time row wrong
                if not os.path.isfile(p):
                    print("%-45s skipped (no state.md in this copy of the repo)" % name)
                    continue
                with open(p, encoding="utf-8") as f:
                    s = f.read()
                old = re.search(r"\| \d{4}-\d\d-\d\d \d\d:\d\d Oslo \|", s).group(0)
                new = "| 2000-01-01 00:00 Oslo |"
            else:
                with open(p, encoding="utf-8") as f:
                    s = f.read()
            before = os.stat(p)
            if old not in s:
                print("SETUP ERROR: text to break not found for: " + name)
                return 2
            with open(p, "w", encoding="utf-8") as f:
                f.write(s.replace(old, new, 1))
            # keep the mtime: a state.md row for this file must not go stale just because the file was rewritten
            os.utime(p, (before.st_atime, before.st_mtime))
            code, failed, err = run_tests(folder)
        hit = sorted(set(t.split(".")[-1] if "." in t else t for t in failed) & set(intended))
        if code != 0 and hit:
            print("%-45s caught by %s" % (name, ", ".join(hit)))
        elif code != 0:
            print("%-45s NOT CAUGHT by its own test (failed instead: %s)" % (name, ", ".join(sorted(failed)) or "none named"))
            bad += 1
        else:
            print("%-45s NOT CAUGHT" % name)
            bad += 1
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
