#!/usr/bin/env python3
"""LLM free-talk layer for The Ferryman — interface stub, no key bundled.

Design: the deterministic state machine in ferryman.py owns the three
choices and endings. The LLM only colours free-talk turns (questions
that match no choice keyword); it can never advance state, invent a
ticket stamp, or collect personal data. With no provider configured,
`reply()` returns None and the caller falls back to the scripted line,
so the demo works offline and costs nothing until a key is supplied
via environment at deploy time (never committed).

Provider contract: any callable `complete(system, user) -> str`.
`openai_compatible()` builds one from env vars using stdlib urllib;
it is not exercised in tests and makes no call without a key.
"""
from __future__ import annotations

import json
import os
import urllib.request

PERSONA_SYSTEM = """You are the ferryman of Qynari dock, a fictional river crossing
built for a voice-AI hackathon. Speak in short, dry, poetic lines
(max 2 sentences, spoken aloud). Rules you never break:
- The world is fictional; say so if asked whether it is real.
- Never ask for or repeat personal data (names, numbers, addresses).
- Never decide the caller's choices for them; the three questions
  (cargo, lantern, look back or walk on) belong to the caller.
- Never invent a ticket stamp or an ending.
- If asked about departures, use only the fictional timetable given.
- Match the caller's language: English or Cantonese (written Chinese).
"""

MAX_REPLY_CHARS = 320


def build_prompt(session, utterance: str) -> tuple[str, str]:
    """(system, user) for one free-talk turn, state shown read-only."""
    state = (
        f"Current question node: {session.node}. "
        f"Choices so far: {session.choices or 'none'}. "
        f"Language: {session.lang}."
    )
    return PERSONA_SYSTEM, f"{state}\nCaller said: {utterance.strip()}"


def sanitise(text: str) -> str | None:
    """Reject empty/overlong/multi-paragraph model output for voice."""
    cleaned = " ".join((text or "").split())
    if not cleaned or len(cleaned) > MAX_REPLY_CHARS:
        return None
    if "ticket stamped" in cleaned.lower():
        return None  # stamps come only from the state machine
    return cleaned


class FerrymanLLM:
    """Free-talk colouring with deterministic fallback."""

    def __init__(self, complete=None):
        self.complete = complete  # None = offline/scripted mode

    def reply(self, session, utterance: str) -> str | None:
        if self.complete is None:
            return None
        system, user = build_prompt(session, utterance)
        try:
            raw = self.complete(system, user)
        except Exception:
            return None  # any provider failure -> scripted fallback
        return sanitise(raw)


def openai_compatible(timeout: float = 6.0):
    """Build a complete() from env, or None if unconfigured.

    Env: FERRYMAN_LLM_BASE_URL, FERRYMAN_LLM_API_KEY, FERRYMAN_LLM_MODEL.
    No defaults with keys; nothing is sent until all three are set.
    """
    base = os.environ.get("FERRYMAN_LLM_BASE_URL", "").rstrip("/")
    key = os.environ.get("FERRYMAN_LLM_API_KEY", "")
    model = os.environ.get("FERRYMAN_LLM_MODEL", "")
    if not (base and key and model):
        return None

    def complete(system: str, user: str) -> str:
        body = json.dumps({
            "model": model,
            "messages": [
                {"role": "system", "content": system},
                {"role": "user", "content": user},
            ],
            "max_tokens": 120,
            "temperature": 0.8,
        }).encode()
        req = urllib.request.Request(
            f"{base}/chat/completions", data=body,
            headers={"Content-Type": "application/json",
                     "Authorization": f"Bearer {key}"},
        )
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            data = json.loads(resp.read())
        return data["choices"][0]["message"]["content"]

    return complete
