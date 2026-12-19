"""Free, no-key branch source: grows subtopics from Wikipedia articles.

A topic becomes an article; its sections become branches. Tapping a section branch
opens its sub-sections, or, when it has none, the best matching article of its own.
So the map can keep growing as deep as Wikipedia goes.
"""
from __future__ import annotations

import html
import re

import requests

API = "https://en.wikipedia.org/w/api.php"
HEADERS = {"User-Agent": "Infomap/1.0 (https://github.com/regyap/branchout)"}
SKIP = {"see also", "references", "notes", "further reading", "external links", "bibliography", "sources",
        "citations", "footnotes", "gallery", "explanatory notes", "works cited", "general references",
        "notes and references", "bibliography and further reading", "selected works", "filmography",
        "discography", "awards", "external links and further reading"}
HEADING = re.compile(r"^(={2,6})\s*(.+?)\s*\1\s*$", re.M)


class WikiError(Exception):
    pass


def _get(params: dict) -> dict:
    p = {"format": "json", "formatversion": 2, "origin": "*", **params}
    r = requests.get(API, params=p, headers=HEADERS, timeout=15)
    r.raise_for_status()
    return r.json()


def search(query: str, limit: int = 1) -> list[dict]:
    data = _get({"action": "query", "list": "search", "srsearch": query, "srlimit": limit, "srnamespace": 0})
    return data.get("query", {}).get("search", [])


def article_text(title: str) -> tuple[str, str]:
    """(resolved title, plain text with == headings ==)."""
    data = _get({"action": "query", "prop": "extracts", "explaintext": 1, "exsectionformat": "wiki",
                 "redirects": 1, "titles": title})
    pages = data.get("query", {}).get("pages", [])
    if not pages or pages[0].get("missing"):
        raise WikiError(f"No Wikipedia article for “{title}”.")
    return pages[0]["title"], pages[0].get("extract", "")


def sentences(text: str, n: int) -> str:
    text = re.sub(r"\s+", " ", text).strip()
    parts = re.split(r"(?<=[.!?])\s+(?=[A-Z0-9“\"(])", text)
    return " ".join(parts[:n]).strip()


def short(text: str, limit: int) -> str:
    return text if len(text) <= limit else text[: limit - 1].rsplit(" ", 1)[0] + "…"


def parse_sections(text: str) -> tuple[str, list[dict]]:
    """Lead text, and a flat list of {level, title, text} in order."""
    marks = list(HEADING.finditer(text))
    lead = text[: marks[0].start()] if marks else text
    secs = []
    for i, m in enumerate(marks):
        end = marks[i + 1].start() if i + 1 < len(marks) else len(text)
        secs.append({"level": len(m.group(1)), "title": m.group(2).strip(), "text": text[m.end():end].strip()})
    return lead.strip(), secs


def children_of(secs: list[dict], idx: int | None, level: int) -> list[dict]:
    """Direct sub-sections of secs[idx] (or top-level sections when idx is None)."""
    out, start = [], 0 if idx is None else idx + 1
    for s in secs[start:]:
        if s["level"] < level:
            break
        if s["level"] == level and s["title"].lower() not in SKIP:
            out.append(s)
    return out


def own_text(secs: list[dict], s: dict) -> str:
    """A section's text, or its first sub-section's text when it only introduces sub-sections."""
    if s["text"]:
        return s["text"]
    i = secs.index(s)
    return secs[i + 1]["text"] if i + 1 < len(secs) and secs[i + 1]["level"] > s["level"] else ""


def as_branches(article: str, secs: list[dict], picks: list[dict], existing: set[str]) -> list[dict]:
    out = []
    for s in picks:
        if s["title"].lower() in existing:
            continue
        blurb = short(sentences(own_text(secs, s), 1), 180) or f"Part of the {article} article."
        out.append({"title": short(s["title"], 60), "blurb": blurb,
                    "wiki": {"article": article, "section": s["title"], "level": s["level"]}})
    return out[:6]


def branch(path: list[str], existing: list[str], hint: dict | None = None) -> dict:
    topic = path[-1]
    have = {e.lower() for e in existing}

    # 1. A section branch: open its sub-sections.
    if hint and hint.get("article") and hint.get("section"):
        article, text = article_text(hint["article"])
        lead, secs = parse_sections(text)
        idx = next((i for i, s in enumerate(secs) if s["title"] == hint["section"]), None)
        if idx is not None:
            subs = children_of(secs, idx, secs[idx]["level"] + 1)
            got = as_branches(article, secs, subs, have)
            if got:
                return {"summary": short(sentences(own_text(secs, secs[idx]), 2), 400), "subtopics": got}

    # 2. Otherwise find the best article (with the root topic as context, so "Pods" means Kubernetes pods).
    query = topic if len(path) == 1 else f"{topic} {path[0]}"
    if hint and hint.get("article") and not hint.get("section"):
        target = hint["article"]           # a related-article branch: open that article
    else:
        hits = search(query, 1) or search(topic, 1)
        if not hits:
            raise WikiError(f"Wikipedia has nothing on “{topic}”.")
        target = hits[0]["title"]
    article, text = article_text(target)
    lead, secs = parse_sections(text)
    got = as_branches(article, secs, children_of(secs, None, 2), have)

    # 3. A short article with few sections: related articles instead.
    if len(got) < 3:
        for h in search(query, 8):
            t = h["title"]
            if t.lower() in have or t == article or any(g["title"] == t for g in got):
                continue
            snip = html.unescape(re.sub(r"<[^>]+>", "", h.get("snippet", "")))
            got.append({"title": short(t, 60), "blurb": short(sentences(snip, 1) or snip, 180),
                        "wiki": {"article": t}})
            if len(got) >= 5:
                break
    if not got:
        raise WikiError("No more branches found on Wikipedia for this card.")
    return {"summary": short(sentences(lead, 2), 400), "subtopics": got[:6]}
