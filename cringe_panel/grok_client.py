"""The only module that talks to Grok. It reads the key from the XAI_API_KEY environment variable.

Everything else calls client.panel(text, apology, want_rewrite) and gets reply text back, so tests use MockClient and
never need a key, a network or the xai-sdk package. This API path has not been run with a key yet.
"""
from __future__ import annotations

import os
from dataclasses import dataclass

from .prompts import SYSTEM_PROMPT, build_user_message
from .schema import (APOLOGY_MARKERS, QUOTE_MAX_CHARS, QUOTE_MIN_CHARS, REWRITE_MAX_CHARS, ROLES, SEVERITY_MAX,
                     SEVERITY_MIN, WHY_MAX_CHARS)

KEY_ENV = "XAI_API_KEY"
MODEL = "grok-4.7"
# USD per 1 million tokens, from the xAI docs models page https://docs.x.ai/docs/models (read 2026-12-15 for Cringe Index).
PRICE_INPUT_PER_M = 2.00
PRICE_OUTPUT_PER_M = 6.00


class MissingKeyError(RuntimeError):
    pass


class SdkMissingError(RuntimeError):
    pass


class ClientError(RuntimeError):
    """The call failed. The message never contains the key."""


@dataclass
class Usage:
    input_tokens: int = 0
    output_tokens: int = 0
    reasoning_tokens: int = 0


@dataclass
class ClientResult:
    text: str
    usage: Usage


class MockClient:
    """Offline stand-in. Returns canned reply texts in order; the last one repeats. Never calls anything."""

    def __init__(self, replies):
        self.replies = [replies] if isinstance(replies, str) else list(replies)
        self.model = "mock"
        self.calls = []

    def panel(self, text, apology, want_rewrite) -> ClientResult:
        self.calls.append({"text": text, "apology": apology, "want_rewrite": want_rewrite})
        return ClientResult(self.replies[min(len(self.calls), len(self.replies)) - 1], Usage())


def _scrub(text: str, key: str) -> str:
    return text.replace(key, "***") if key else text


class GrokClient:
    """Calls Grok through the official xai-sdk. Needs XAI_API_KEY in the environment."""

    def __init__(self, model: str = MODEL, environ=None):
        key = (environ if environ is not None else os.environ).get(KEY_ENV, "").strip()
        if not key:
            raise MissingKeyError(
                "%s is not set, so the API path cannot run. Nothing was sent anywhere. Cringe Panel only reads the key "
                "from that environment variable. Without a key, use bot mode (prepare, rewrite-prompt, check --work), "
                "see README.md." % KEY_ENV)
        self._key = key
        self.model = model

    def _sdk(self):
        try:
            import xai_sdk  # noqa: F401
            from xai_sdk.chat import system, user
            from pydantic import BaseModel, Field
        except ImportError:
            raise SdkMissingError("The xai-sdk package is not installed. Run: pip install -r requirements.txt")
        return xai_sdk, system, user, BaseModel, Field

    def _reply_model(self, BaseModel, Field):
        from typing import List, Literal

        class Attack(BaseModel):
            role: Literal[tuple(ROLES)]  # type: ignore[valid-type]
            quote: str = Field(min_length=QUOTE_MIN_CHARS, max_length=QUOTE_MAX_CHARS)
            why: str = Field(min_length=1, max_length=WHY_MAX_CHARS)
            severity: int = Field(ge=SEVERITY_MIN, le=SEVERITY_MAX)

        class Marker(BaseModel):
            marker: Literal[tuple(APOLOGY_MARKERS)]  # type: ignore[valid-type]
            present: bool
            quote: str = Field(max_length=QUOTE_MAX_CHARS)

        class Reply(BaseModel):
            attacks: List[Attack]
            apology_markers: List[Marker]
            rewrite: str = Field(max_length=REWRITE_MAX_CHARS)

        return Reply

    def panel(self, text, apology, want_rewrite) -> ClientResult:
        xai_sdk, system, user, BaseModel, Field = self._sdk()
        reply_model = self._reply_model(BaseModel, Field)
        try:
            client = xai_sdk.Client(api_key=self._key)
            # store_messages=False: drafts can be private, so this call opts out of xAI's stored responses.
            chat = client.chat.create(model=self.model, store_messages=False, response_format=reply_model)
            chat.append(system(SYSTEM_PROMPT))
            chat.append(user(build_user_message(text, apology, want_rewrite)))
            response = chat.sample()
            u = response.usage
            return ClientResult(response.content, Usage(int(u.prompt_tokens), int(u.completion_tokens), int(u.reasoning_tokens)))
        except Exception as e:  # network, auth, quota, server errors
            raise ClientError("%s: %s" % (type(e).__name__, _scrub(str(e), self._key)[:200]))


def run_api(client, draft: str, apology: bool):
    """Two calls at most: the panel plus one rewrite on the draft, then the panel on that rewrite. Returns (reply1, reply2)."""
    from .panel import check_rewrite
    from .schema import ReplyError, parse_reply

    r1 = client.panel(draft, apology, True).text
    try:
        rewrite = parse_reply(r1)["rewrite"]
    except ReplyError:
        return r1, None
    if check_rewrite(draft, rewrite):
        return r1, None
    return r1, client.panel(rewrite.strip(), apology, False).text
