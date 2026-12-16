"""Bot mode: no API call. A Grok Bot agent reads a prompt file and writes a reply file; the code checks the reply.

  prepare         reads the draft and writes prompt-1.md and prepare.json to a work folder the user names.
  rewrite-prompt  reads reply-1.json, takes its one rewrite and writes prompt-2.md and round2.json.
  check --work    reads reply-1.json and reply-2.json and runs the same quote-lock and scoring as the API path.

A saved reply gets no retry. The draft is never written anywhere except inside the prompt file in the work folder.
"""
from __future__ import annotations

import hashlib
import json
import os

from . import __version__
from .panel import check_rewrite, combine
from .prompts import SYSTEM_PROMPT, build_user_message
from .schema import DRAFT_MAX_CHARS, ReplyError, parse_reply

DEFAULT_LABEL = "grok-bot"
MAX_REPLY_BYTES = 200_000
FENCE = "\x60" * 3
EXAMPLE = ('{"attacks": [{"role": "journalist", "quote": "<copied word for word>", "why": "<one sentence>", "severity": 2}], '
           '"apology_markers": [], "rewrite": "<one safer rewrite, or empty>"}')


class BotModeError(Exception):
    """Setup or integrity problem. The message says what to fix."""


def sha256_text(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def read_draft(path) -> str:
    try:
        with open(path, encoding="utf-8") as f:
            text = f.read()
    except (OSError, UnicodeDecodeError) as e:
        raise BotModeError("cannot read the draft %s (%s)" % (path, type(e).__name__))
    if not text.strip():
        raise BotModeError("the draft %s is empty" % path)
    if len(text) > DRAFT_MAX_CHARS:
        raise BotModeError("the draft is %d characters; the limit is %d" % (len(text), DRAFT_MAX_CHARS))
    return text


def read_reply(path) -> str:
    try:
        if os.path.getsize(path) > MAX_REPLY_BYTES:
            raise BotModeError("reply file %s is larger than %d bytes" % (path, MAX_REPLY_BYTES))
        with open(path, "rb") as f:
            return f.read().decode("utf-8", "replace")
    except OSError as e:
        raise BotModeError("cannot read the reply file %s (%s)" % (path, e.strerror or type(e).__name__))


def _json(path):
    try:
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        raise BotModeError("%s is missing or not readable JSON" % path)


def _write_json(path, data):
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=1)
        f.write("\n")


def prompt_file(text: str, apology: bool, want_rewrite: bool, reply_name: str, round_no: int) -> str:
    return "\n".join([
        "# Cringe Panel: round %d prompt for a bot" % round_no,
        "",
        "This file is self-contained. Answer from this text only. Do not search, open links or use memory.",
        "",
        "## How to answer",
        "",
        "1. Write your reply as valid JSON, and nothing else, to %s in this work folder." % reply_name,
        "2. Every quote must be copied word for word from the text between <draft> and </draft>. Same capital letters, same punctuation.",
        "3. An attack or marker whose quote is not in that text is dropped by code. Do not give a score; code computes it.",
        "4. Do not edit the prompt or the .json files the tool wrote. The check step compares hashes.",
        "",
        "Reply shape:",
        "",
        FENCE,
        EXAMPLE,
        FENCE,
        "",
        "## Instructions",
        "",
        SYSTEM_PROMPT,
        "",
        "## Input",
        "",
        build_user_message(text, apology, want_rewrite),
        "",
    ])


def prepare(draft_path, work, apology: bool) -> dict:
    draft = read_draft(draft_path)
    os.makedirs(work, exist_ok=True)
    for stale in ("round2.json", "prompt-2.md", "check.json"):
        if os.path.exists(os.path.join(work, stale)):
            os.remove(os.path.join(work, stale))
    prompt = prompt_file(draft, apology, True, "reply-1.json", 1)
    with open(os.path.join(work, "prompt-1.md"), "w", encoding="utf-8") as f:
        f.write(prompt)
    meta = {"tool": "cringe-panel " + __version__, "apology_mode": apology, "draft_sha256": sha256_text(draft),
            "draft_chars": len(draft), "prompt_sha256": sha256_text(prompt)}
    _write_json(os.path.join(work, "prepare.json"), meta)
    return meta


def _check_draft(work, draft) -> dict:
    meta = _json(os.path.join(work, "prepare.json"))
    if sha256_text(draft) != meta.get("draft_sha256"):
        raise BotModeError("the draft differs from the one prepared in %s (hash mismatch). Nothing was checked. "
                           "Run prepare again." % work)
    return meta


def rewrite_prompt(draft_path, work) -> dict:
    draft = read_draft(draft_path)
    meta = _check_draft(work, draft)
    reply1 = read_reply(os.path.join(work, "reply-1.json"))
    try:
        rewrite = parse_reply(reply1)["rewrite"]
    except ReplyError as e:
        raise BotModeError("reply-1.json is not usable (%s). Write a corrected reply-1.json and run rewrite-prompt again." % e)
    status = check_rewrite(draft, rewrite) or "ok"
    info = {"reply1_sha256": sha256_text(reply1), "rewrite_status": status, "rewrite_sha256": None}
    p2 = os.path.join(work, "prompt-2.md")
    if status == "ok":
        rewrite = rewrite.strip()
        info["rewrite_sha256"] = sha256_text(rewrite)
        with open(p2, "w", encoding="utf-8") as f:
            f.write(prompt_file(rewrite, meta["apology_mode"], False, "reply-2.json", 2))
    elif os.path.exists(p2):
        os.remove(p2)
    _write_json(os.path.join(work, "round2.json"), info)
    return info


def ingest(draft_path, work, apology: bool, label: str = DEFAULT_LABEL) -> dict:
    draft = read_draft(draft_path)
    meta = _check_draft(work, draft)
    if bool(meta.get("apology_mode")) != apology:
        raise BotModeError("this work folder was prepared with apology mode %s; run check with the same setting"
                           % ("on (--apology)" if meta.get("apology_mode") else "off"))
    if not os.path.exists(os.path.join(work, "round2.json")):
        raise BotModeError("round2.json is missing in %s. Run rewrite-prompt after writing reply-1.json." % work)
    r2info = _json(os.path.join(work, "round2.json"))
    reply1 = read_reply(os.path.join(work, "reply-1.json"))
    if sha256_text(reply1) != r2info["reply1_sha256"]:
        raise BotModeError("reply-1.json changed after rewrite-prompt. Run rewrite-prompt again.")
    reply2 = None
    if r2info["rewrite_status"] == "ok":
        reply2 = read_reply(os.path.join(work, "reply-2.json"))
    try:
        result = combine(draft, reply1, reply2, apology)
    except ReplyError as e:
        raise BotModeError("a reply file is not usable (%s). Nothing was scored." % e)
    if result["rewrite"] and sha256_text(result["rewrite"]) != r2info["rewrite_sha256"]:
        raise BotModeError("the rewrite does not match round2.json. Run rewrite-prompt again.")
    summary = {"tool": "cringe-panel " + __version__, "model_label": label, "mode": "bot", "draft_sha256": meta["draft_sha256"],
               "reply1_sha256": r2info["reply1_sha256"], "reply2_sha256": sha256_text(reply2) if reply2 is not None else None,
               "draft_score": result["draft"]["score"],
               "rewrite_score": result["rewrite_run"]["score"] if result["rewrite_run"] else None,
               "attacks_accepted": len(result["draft"]["accepted"]), "attacks_dropped": len(result["draft"]["dropped"])}
    _write_json(os.path.join(work, "check.json"), summary)
    return result
