"""python -m cringe_panel check draft.txt [--apology]

check DRAFT                    API path. Needs the xAI key (see grok_client.py); without it, it exits 2 and sends nothing.
check DRAFT --work W           bot mode: scores the reply files a bot wrote in work folder W.
check DRAFT --mock R1 [R2]     offline: scores saved reply files, for tests and the demo.
prepare DRAFT --work W         bot mode step 1: writes the round 1 prompt.
rewrite-prompt DRAFT --work W  bot mode step 2: takes the one rewrite from reply-1.json and writes the round 2 prompt.
"""
from __future__ import annotations

import argparse
import sys

from . import botmode, grok_client, report
from .panel import combine
from .schema import ReplyError


def _err(msg) -> int:
    print("cringe-panel: " + msg, file=sys.stderr)
    return 2


def cmd_check(a) -> int:
    try:
        draft = botmode.read_draft(a.draft)
    except botmode.BotModeError as e:
        return _err(str(e))
    if a.work and a.mock:
        return _err("use --work or --mock, not both")
    try:
        if a.work:
            result, label, mode = botmode.ingest(a.draft, a.work, a.apology, a.label), a.label, "bot"
        elif a.mock:
            client = grok_client.MockClient([botmode.read_reply(p) for p in a.mock])
            r1, r2 = grok_client.run_api(client, draft, a.apology)
            result, label, mode = combine(draft, r1, r2, a.apology), client.model, "mock"
        else:
            client = grok_client.GrokClient()
            r1, r2 = grok_client.run_api(client, draft, a.apology)
            result, label, mode = combine(draft, r1, r2, a.apology), client.model, "api"
    except (grok_client.MissingKeyError, grok_client.SdkMissingError, grok_client.ClientError, botmode.BotModeError) as e:
        return _err(str(e))
    except ReplyError as e:
        print("cringe-panel: the reply is not usable (%s). Nothing was scored." % e, file=sys.stderr)
        return 1
    text = report.render(result, label, mode, botmode.sha256_text(draft))
    if a.out:
        with open(a.out, "w", encoding="utf-8") as f:
            f.write(text)
    sys.stdout.write(text)
    return 0


def cmd_prepare(a) -> int:
    try:
        meta = botmode.prepare(a.draft, a.work, a.apology)
    except botmode.BotModeError as e:
        return _err(str(e))
    print("prepared %s: write reply-1.json there by following prompt-1.md, then run rewrite-prompt (draft %d chars, apology mode %s)"
          % (a.work, meta["draft_chars"], "on" if meta["apology_mode"] else "off"))
    return 0


def cmd_rewrite_prompt(a) -> int:
    try:
        info = botmode.rewrite_prompt(a.draft, a.work)
    except botmode.BotModeError as e:
        return _err(str(e))
    if info["rewrite_status"] == "ok":
        print("wrote prompt-2.md in %s: write reply-2.json by following it, then run check --work" % a.work)
    else:
        print("no rewrite to panel (%s); run check --work now" % info["rewrite_status"])
    return 0


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="python -m cringe_panel", description="Five hostile readers attack a draft; code keeps only quoted attacks.")
    sub = ap.add_subparsers(dest="cmd", required=True)
    c = sub.add_parser("check", help="score a draft and print the report")
    c.add_argument("draft")
    c.add_argument("--apology", action="store_true", help="also score the 7 apology markers")
    c.add_argument("--work", help="bot mode work folder holding reply-1.json and reply-2.json")
    c.add_argument("--mock", nargs="+", metavar="REPLY", help="offline: saved reply files (round 1, then round 2)")
    c.add_argument("--label", default=botmode.DEFAULT_LABEL, help="model label for bot mode (default grok-bot)")
    c.add_argument("--out", help="also write the report to this file")
    p = sub.add_parser("prepare", help="bot mode: write the round 1 prompt")
    p.add_argument("draft")
    p.add_argument("--work", required=True)
    p.add_argument("--apology", action="store_true")
    r = sub.add_parser("rewrite-prompt", help="bot mode: write the round 2 prompt from reply-1.json")
    r.add_argument("draft")
    r.add_argument("--work", required=True)
    a = ap.parse_args(argv)
    return {"check": cmd_check, "prepare": cmd_prepare, "rewrite-prompt": cmd_rewrite_prompt}[a.cmd](a)
