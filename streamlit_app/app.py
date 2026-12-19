"""Project Infomap, Streamlit edition: a mind map that grows as you tap.

The map is drawn by a small custom component (mindmap/index.html) with the same look as
the Angular app. Python keeps the trees and calls Claude; the component only reports taps.
"""
from __future__ import annotations

import json
from pathlib import Path

import streamlit as st
import streamlit.components.v1 as components

import brancher
from topics import new_id, starter_maps

st.set_page_config(page_title="Project Infomap · mind map that grows as you go", page_icon="🌳",
                   layout="wide", initial_sidebar_state="collapsed")

# Cobalt page, no Streamlit padding, so the map fills the screen like the Angular app.
st.markdown("""
<style>
.stApp, [data-testid="stAppViewContainer"], [data-testid="stHeader"] { background: #2340d8; }
[data-testid="stHeader"] * { color: #fff; }
.block-container, [data-testid="stMainBlockContainer"] { padding: 0 !important; max-width: none !important; }
[data-testid="stMain"] iframe { display: block; }
</style>
""", unsafe_allow_html=True)

mindmap = components.declare_component("mindmap", path=str(Path(__file__).parent / "mindmap"))

# ---------------------------------------------------------------- state
S = st.session_state


def init_state(maps: list[dict] | None = None) -> None:
    S.maps = maps or starter_maps()
    S.root_id = S.maps[0]["id"]
    S.selected = S.root_id
    first = S.maps[0].get("children") or []
    S.open = {m["id"] for m in S.maps} | ({first[0]["id"]} if first else set())
    S.undo = None
    S.error = None
    S.reveal = None


if "maps" not in S:
    init_state()
S.setdefault("last_eid", None)


def root() -> dict:
    return next((m for m in S.maps if m["id"] == S.root_id), S.maps[0])


def find_path(node: dict, target: str) -> list[dict] | None:
    if node["id"] == target:
        return [node]
    for c in node.get("children") or []:
        p = find_path(c, target)
        if p:
            return [node] + p
    return None


def node_of(node_id: str) -> dict | None:
    p = find_path(root(), node_id)
    return p[-1] if p else None


# ---------------------------------------------------------------- actions (same rules as the Angular app)
def grow(node_id: str) -> None:
    path = find_path(root(), node_id)
    if not path:
        return
    n = path[-1]
    S.selected = node_id
    S.error = None
    try:
        r, _ = brancher.branch([x["title"] for x in path], [c["title"] for c in n.get("children") or []],
                               n.get("wiki"))
        if r["summary"] and not n.get("summary"):
            n["summary"] = r["summary"]
        n.setdefault("children", []).extend(
            {"id": new_id(), "title": s["title"], "blurb": s["blurb"], "children": [],
             **({"wiki": s["wiki"]} if s.get("wiki") else {})} for s in r["subtopics"])
        S.open.add(node_id)
        S.reveal = node_id
    except brancher.BranchError as e:
        S.error = {"id": node_id, "msg": str(e)}
        S.open.add(node_id)
    except Exception:  # noqa: BLE001
        S.error = {"id": node_id, "msg": "Couldn’t grow branches this time. Try again or add one by hand."}
        S.open.add(node_id)


def toggle(node_id: str) -> None:
    n = node_of(node_id)
    if not n:
        return
    S.selected, S.error = node_id, None
    if node_id in S.open:
        S.open.discard(node_id)
    elif not n.get("children") and brancher.engines():
        grow(node_id)
    else:
        S.open.add(node_id)
        S.reveal = node_id


def add(node_id: str, title: str) -> None:
    n = node_of(node_id)
    if n and title.strip():
        n.setdefault("children", []).append(
            {"id": new_id(), "title": title.strip()[:80], "blurb": "Added by you.", "custom": True, "children": []})
        S.open.add(node_id)
        S.selected = node_id


def remove(node_id: str) -> None:
    path = find_path(root(), node_id)
    if not path or len(path) < 2:
        return
    parent, n = path[-2], path[-1]
    idx = parent["children"].index(n)
    parent["children"].pop(idx)
    S.undo = {"parent": parent["id"], "node": n, "index": idx}
    if find_path(n, S.selected):
        S.selected = parent["id"]


def restore() -> None:
    u = S.undo
    if u:
        for m in S.maps:
            p = find_path(m, u["parent"])
            if p:
                p[-1].setdefault("children", []).insert(u["index"], u["node"])
                break
    S.undo = None


def start(title: str) -> None:
    title = title.strip()
    if not title:
        return
    n = {"id": new_id(), "title": title[:80], "blurb": "A topic you started.", "custom": True, "children": []}
    S.maps.insert(0, n)
    S.root_id = S.selected = n["id"]
    S.open.add(n["id"])
    S.error = None
    if brancher.engines():
        grow(n["id"])


def switch(map_id: str) -> None:
    S.root_id = S.selected = map_id
    S.open.add(map_id)
    S.error = None


def expand_all() -> None:
    def walk(n):
        if n.get("children"):
            S.open.add(n["id"])
            for c in n["children"]:
                walk(c)
    walk(root())


def fold_all() -> None:
    def walk(n):
        S.open.discard(n["id"])
        for c in n.get("children") or []:
            walk(c)
    walk(root())
    S.open.add(root()["id"])
    S.selected = root()["id"]


def delete_map() -> None:
    if len(S.maps) > 1:
        S.maps = [m for m in S.maps if m["id"] != S.root_id]
        switch(S.maps[0]["id"])


def dismiss_undo() -> None:
    S.undo = None


ACTIONS = {
    "toggle": lambda e: toggle(e.get("node", "")),
    "add": lambda e: add(e.get("node", ""), e.get("title", "")),
    "remove": lambda e: remove(e.get("node", "")),
    "restore": lambda e: restore(),
    "dismiss_undo": lambda e: dismiss_undo(),
    "start": lambda e: start(e.get("title", "")),
    "switch": lambda e: switch(e.get("node", "")),
    "expand": lambda e: expand_all(),
    "fold": lambda e: fold_all(),
    "delete_map": lambda e: delete_map(),
    "reset": lambda e: init_state(),
}

# The component's last tap is in session_state before it's drawn again: apply it first,
# so this run draws the result (and a Claude call happens while the old map stays on screen).
S.reveal = None
ev = S.get("mindmap")
if isinstance(ev, dict) and ev.get("eid") and ev["eid"] != S.last_eid:
    S.last_eid = ev["eid"]
    ACTIONS.get(ev.get("action"), lambda e: None)(ev)


# ---------------------------------------------------------------- sidebar: settings and files
def to_markdown(n: dict, depth: int = 0) -> str:
    line = f"{'  ' * depth}- **{n['title']}**" + (f": {n['blurb']}" if n.get("blurb") else "")
    return "\n".join([line] + [to_markdown(c, depth + 1) for c in n.get("children") or []])


with st.sidebar:
    st.title("🌳 Infomap settings")
    if not brancher.key_from_server():
        st.text_input("Your Anthropic API key (optional)", key="user_api_key", type="password",
                      help="Used only in this session to grow branches with Claude. Not saved anywhere.")
    avail = brancher.engines()
    if "claude" in avail:
        st.success(f"Branches by Claude (`{brancher.claude_model()}`)", icon="✨")
    elif "ollama" in avail:
        st.info(f"Branches by local Ollama (`{brancher.ollama_model()}`)", icon="💻")
    else:
        st.info("Branches come from **Wikipedia** (free). Add an Anthropic API key to grow them with Claude.",
                icon="📚")

    st.divider()
    st.download_button("⬇ This tree as Markdown", f"# {root()['title']}\n\n{to_markdown(root())}\n",
                       file_name=f"{root()['title']}.md", width="stretch")
    st.download_button("⬇ Save all trees (JSON)", json.dumps(S.maps, ensure_ascii=False, indent=1),
                       file_name="infomap.json", mime="application/json", width="stretch")
    up = st.file_uploader("Load trees (JSON)", type="json")
    if up is not None and S.get("loaded_file") != up.file_id:
        try:
            data = json.load(up)
            assert isinstance(data, list) and data and data[0].get("id")
            init_state(data)
            S.loaded_file = up.file_id
            st.rerun()
        except Exception:
            st.error("That file isn't an Infomap save.")

# ---------------------------------------------------------------- the map
mindmap(
    maps=[{"id": m["id"], "title": m["title"]} for m in S.maps],
    root=root(),
    open=sorted(S.open),
    selected=S.selected,
    error=S.error,
    undo=S.undo["node"]["title"] if S.undo else None,
    engine=(brancher.engines() or [""])[0],
    reveal=S.reveal,
    key="mindmap",
    default=None,
)
