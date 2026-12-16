import json
import os
import shutil
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DRAFTS = os.path.join(ROOT, "samples", "drafts")
BOTRUN = os.path.join(ROOT, "samples", "bot-run")
REPORTS = os.path.join(ROOT, "reports")

DRAFT = "Our new name drops the vowels because the future doesn't need them. Prices go up 15% from Monday."
REWRITE = "We are changing our name. Prices will rise 15% from Monday, and we are telling you early."


def att(role, quote, severity=2, why="a reason"):
    return {"role": role, "quote": quote, "why": why, "severity": severity}


def reply(attacks=(), markers=(), rewrite="", **extra):
    d = {"attacks": list(attacks), "apology_markers": list(markers), "rewrite": rewrite}
    d.update(extra)
    return json.dumps(d)


def tmpdir():
    return tempfile.TemporaryDirectory()


def read_text(path):
    with open(path, encoding="utf-8") as f:
        return f.read()


def write_text(path, text):
    with open(path, "w", encoding="utf-8") as f:
        f.write(text)


def copy_tree(src, dst):
    shutil.copytree(src, dst)
    return dst
