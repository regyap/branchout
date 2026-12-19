"""Grows subtopics. Same prompt and JSON shape as src/app/brancher.ts.

Fallback chain:
1. Claude, via the Anthropic API. The key comes from st.secrets / the environment
   (server), or from the visitor's own key typed into the sidebar (GitHub Pages build).
2. A local Ollama model (OLLAMA_HOST / OLLAMA_MODEL), if one is running (server only)
3. Wikipedia (free, no key): an article's sections become branches (see wiki.py)

Uses plain `requests` (no SDK) so the same code runs on a server and, via stlite
+ pyodide-http, entirely in the browser.
"""
from __future__ import annotations

import json
import os
import sys

import requests

IN_BROWSER = sys.platform == "emscripten"  # running under stlite / Pyodide
DEFAULT_CLAUDE_MODEL = "claude-haiku-4-5"
DEFAULT_OLLAMA_MODEL = "qwen2.5:0.5b"


class BranchError(Exception):
    def __init__(self, msg: str, code: str = "error"):
        super().__init__(msg)
        self.code = code


def _setting(name: str, default: str = "") -> str:
    try:
        import streamlit as st
        if name in st.secrets:
            return str(st.secrets[name])
    except Exception:
        pass
    return os.environ.get(name, default)


def claude_key() -> str:
    key = _setting("ANTHROPIC_API_KEY")
    if key:
        return key
    try:  # a visitor's own key, typed into the sidebar; lives only in their session
        import streamlit as st
        return str(st.session_state.get("user_api_key", "")).strip()
    except Exception:
        return ""


def key_from_server() -> bool:
    return bool(_setting("ANTHROPIC_API_KEY"))


def claude_model() -> str:
    return _setting("ANTHROPIC_MODEL", DEFAULT_CLAUDE_MODEL)


def ollama_host() -> str:
    return _setting("OLLAMA_HOST", "http://localhost:11434").rstrip("/")


def ollama_model() -> str:
    return _setting("OLLAMA_MODEL", DEFAULT_OLLAMA_MODEL)


def ollama_up() -> bool:
    if IN_BROWSER:
        return False
    try:
        return requests.get(f"{ollama_host()}/api/tags", timeout=1).ok
    except Exception:
        return False


def engines() -> list[str]:
    """Engines that are usable right now, in fallback order."""
    out = []
    if claude_key():
        out.append("claude")
    if ollama_up():
        out.append("ollama")
    out.append("wikipedia")  # always there as the free fallback
    return out


def build_prompt(path: list[str], existing: list[str]) -> str:
    topic = path[-1]
    already = f"Already listed (do not repeat): {'; '.join(existing)}" if existing else ""
    return f"""You power a topic explorer where people drill from a broad topic into ever more specific subtopics.
Path so far: {' > '.join(path)}
Current topic: "{topic}"
{already}

Return ONLY JSON, no prose, in exactly this shape:
{{"summary":"2 plain sentences explaining {topic} in the context of the path","subtopics":[{{"title":"max 5 words","blurb":"one sentence, max 18 words"}}]}}
Give 5 distinct subtopics, each narrower than "{topic}" and each worth exploring further. Be accurate and concrete."""


def extract_json(text: str) -> dict:
    start, end = text.find("{"), text.rfind("}")
    if start < 0 or end <= start:
        raise BranchError("The model didn't return JSON.")
    return json.loads(text[start:end + 1])


def clean(raw: dict) -> dict:
    subs = raw.get("subtopics") if isinstance(raw, dict) else None
    subs = [s for s in (subs or []) if isinstance(s, dict) and str(s.get("title", "")).strip()]
    subs = [{"title": str(s["title"]).strip()[:60], "blurb": str(s.get("blurb", "")).strip()[:200]}
            for s in subs[:6]]
    if not subs:
        raise BranchError("The model returned no subtopics.")
    return {"summary": str(raw.get("summary", ""))[:500], "subtopics": subs}


def _ask_claude(prompt: str) -> dict:
    headers = {
        "x-api-key": claude_key(),
        "anthropic-version": "2023-06-01",
        "content-type": "application/json",
    }
    if IN_BROWSER:  # the call goes straight from the visitor's browser to Anthropic
        headers["anthropic-dangerous-direct-browser-access"] = "true"
    r = requests.post(
        "https://api.anthropic.com/v1/messages",
        headers=headers,
        json={
            "model": claude_model(),
            "max_tokens": 800,
            "system": "You reply with a single JSON object and nothing else.",
            "messages": [{"role": "user", "content": prompt}],
        },
        timeout=60,
    )
    if r.status_code == 429:
        raise BranchError("Too many requests. Wait a moment and try again.", "rate_limited")
    if r.status_code in (401, 403):
        raise BranchError("The Anthropic API key was rejected.", "auth")
    if r.status_code == 404:
        raise BranchError(f"Model `{claude_model()}` wasn't found. Set ANTHROPIC_MODEL.", "model")
    r.raise_for_status()
    text = "".join(b.get("text", "") for b in r.json().get("content", []) if b.get("type") == "text")
    return extract_json(text)


def _ask_ollama(prompt: str) -> dict:
    r = requests.post(
        f"{ollama_host()}/api/chat",
        json={
            "model": ollama_model(),
            "stream": False,
            "format": "json",
            "options": {"temperature": 0.4},
            "messages": [
                {"role": "system", "content": "You reply with a single JSON object and nothing else."},
                {"role": "user", "content": prompt},
            ],
        },
        timeout=120,
    )
    r.raise_for_status()
    return extract_json(r.json()["message"]["content"])


ASK = {"claude": _ask_claude, "ollama": _ask_ollama}


def _from_wiki(path: list[str], existing: list[str], hint: dict | None) -> dict:
    import wiki
    try:
        r = wiki.branch(path, existing, hint)
    except wiki.WikiError as e:
        raise BranchError(str(e), "wiki_empty") from e
    out = clean(r)
    for s, raw in zip(out["subtopics"], r["subtopics"]):  # keep where each branch came from
        if raw.get("wiki"):
            s["wiki"] = raw["wiki"]
    return out


def branch(path: list[str], existing: list[str], hint: dict | None = None) -> tuple[dict, str]:
    """Returns (branches, engine_used). Tries each available engine in order.
    `hint` is the node's Wikipedia source, if it came from Wikipedia."""
    prompt = build_prompt(path, existing)
    available = engines()
    last: Exception | None = None
    for name in available:
        try:
            if name == "wikipedia":
                return _from_wiki(path, existing, hint), name
            return clean(ASK[name](prompt)), name
        except Exception as e:  # try the next engine
            last = e
    if isinstance(last, BranchError):
        raise last
    raise BranchError("Couldn't grow branches this time. Try again or add one by hand.") from last
