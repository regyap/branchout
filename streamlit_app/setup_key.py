"""Set up your Anthropic API key for Infomap.

  python setup_key.py

1. Asks for the key (hidden as you type), or uses ANTHROPIC_API_KEY if it's already set.
2. Checks it with Anthropic and lists the Claude models it can use.
3. Saves it to .streamlit/secrets.toml for running the app locally (that file is git-ignored).
4. Prints the line to paste into Streamlit Cloud: Manage app -> Settings -> Secrets.
"""
from __future__ import annotations

import getpass
import os
import sys
from pathlib import Path

import requests

DEFAULT_MODEL = "claude-haiku-4-5"
HERE = Path(__file__).resolve().parent
SECRETS = HERE / ".streamlit" / "secrets.toml"


def ask_key() -> str:
    key = os.environ.get("ANTHROPIC_API_KEY", "").strip()
    if key:
        print("Using ANTHROPIC_API_KEY from your environment.")
        return key
    key = getpass.getpass("Paste your Anthropic API key (sk-ant-...), then press Enter: ").strip().strip('"')
    if not key.startswith("sk-ant-"):
        sys.exit("That doesn't look like an Anthropic key (they start with sk-ant-).")
    return key


def check(key: str) -> list[str]:
    r = requests.get("https://api.anthropic.com/v1/models", timeout=20,
                     headers={"x-api-key": key, "anthropic-version": "2023-06-01"})
    if r.status_code in (401, 403):
        sys.exit("Anthropic rejected this key. Copy it again, or create a new one at console.anthropic.com.")
    r.raise_for_status()
    return [m["id"] for m in r.json().get("data", [])]


def pick_model(models: list[str]) -> str:
    if DEFAULT_MODEL in models or not models:
        return DEFAULT_MODEL
    for family in ("haiku", "sonnet", "opus"):
        for m in models:  # newest first, as the API lists them
            if family in m:
                return m
    return models[0]


def save(key: str, model: str) -> None:
    SECRETS.parent.mkdir(exist_ok=True)
    keep = []
    if SECRETS.exists():
        keep = [ln for ln in SECRETS.read_text().splitlines()
                if not ln.strip().startswith(("ANTHROPIC_API_KEY", "ANTHROPIC_MODEL"))]
    lines = keep + [f'ANTHROPIC_API_KEY = "{key}"']
    if model != DEFAULT_MODEL:
        lines.append(f'ANTHROPIC_MODEL = "{model}"')
    SECRETS.write_text("\n".join(lines) + "\n")
    try:
        os.chmod(SECRETS, 0o600)
    except OSError:
        pass


def main() -> None:
    key = ask_key()
    print("Checking the key with Anthropic…")
    models = check(key)
    model = pick_model(models)
    print(f"✅ Key works. {len(models)} models available; Infomap will use {model}.")
    save(key, model)
    print(f"✅ Saved to {SECRETS.relative_to(HERE.parent)} (git-ignored). Run locally with: streamlit run app.py")
    masked = key[:10] + "…" + key[-4:]
    print("\nFor your hosted app, open Manage app → ⋮ → Settings → Secrets and paste:\n")
    print(f'  ANTHROPIC_API_KEY = "{key}"')
    if model != DEFAULT_MODEL:
        print(f'  ANTHROPIC_MODEL = "{model}"')
    print(f"\n(Key {masked}. Clear your terminal afterwards if others can see your screen.)")


if __name__ == "__main__":
    main()
