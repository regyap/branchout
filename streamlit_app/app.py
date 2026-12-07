"""Project Infomap, Streamlit edition: a mind map that grows as you tap."""
from __future__ import annotations

import copy
import json

import streamlit as st

import brancher
from topics import new_id, starter_maps

st.set_page_config(page_title="Project Infomap", page_icon="🌳", layout="wide")

st.markdown("""
<style>
.st-key-tree div[data-testid="stButton"] button { justify-content: flex-start; text-align: left; }
.st-key-tree div[data-testid="stButton"] button > div { justify-content: flex-start; width: 100%; }
div[data-testid="stButton"] button p { white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.blurb { color: #6b7280; font-size: 0.85rem; margin: -0.6rem 0 0.4rem 0; }
.crumbs { font-size: 0.9rem; color: #6b7280; }
</style>
""", unsafe_allow_html=True)

# ---------------------------------------------------------------- state
S = st.session_state


def init_state(maps: list[dict] | None = None) -> None:
    S.maps = maps or starter_maps()
    S.root_id = S.maps[0]["id"]
    S.selected = S.root_id
    first_child = S.maps[0]["children"][0]["id"] if S.maps[0].get("children") else ""
    S.open = {m["id"] for m in S.maps} | {first_child}
    S.undo = None
    S.error = None
    S.pending_grow = None
    S.last_engine = ""


if "maps" not in S:
    init_state()


def root() -> dict:
    return next((m for m in S.maps if m["id"] == S.root_id), S.maps[0])


def find_path(node: dict, target: str) -> list[dict] | None:
    """Nodes from `node` down to the node with id `target`."""
    if node["id"] == target:
        return [node]
    for c in node.get("children") or []:
        p = find_path(c, target)
        if p:
            return [node] + p
    return None


def selected_path() -> list[dict]:
    return find_path(root(), S.selected) or [root()]


def count(n: dict) -> int:
    return 1 + sum(count(c) for c in n.get("children") or [])


def count_shown(n: dict) -> int:
    kids = n.get("children") or []
    return 1 + (sum(count_shown(c) for c in kids) if n["id"] in S.open else 0)


# ---------------------------------------------------------------- actions (button callbacks)
def on_tap(node_id: str) -> None:
    S.selected = node_id
    S.error = None
    node = selected_path()[-1]
    if node_id in S.open:
        S.open.discard(node_id)
    elif not node.get("children") and brancher.engines():
        S.pending_grow = node_id
    else:
        S.open.add(node_id)


def on_grow(node_id: str) -> None:
    S.selected = node_id
    S.pending_grow = node_id


def on_add(node_id: str, key: str) -> None:
    title = S.get(key, "").strip()
    if not title:
        return
    node = (find_path(root(), node_id) or [root()])[-1]
    node.setdefault("children", []).append(
        {"id": new_id(), "title": title[:80], "blurb": "Added by you.", "custom": True, "children": []})
    S.open.add(node_id)
    S[key] = ""


def on_remove(node_id: str) -> None:
    path = find_path(root(), node_id)
    if not path or len(path) < 2:
        return
    parent, node = path[-2], path[-1]
    idx = parent["children"].index(node)
    parent["children"].pop(idx)
    S.undo = {"parent": parent["id"], "node": node, "index": idx}
    S.selected = parent["id"]


def on_restore() -> None:
    u = S.undo
    if not u:
        return
    for m in S.maps:
        p = find_path(m, u["parent"])
        if p:
            p[-1].setdefault("children", []).insert(u["index"], u["node"])
            break
    S.undo = None


def on_new_topic() -> None:
    title = S.get("new_topic", "").strip()
    if not title:
        return
    node = {"id": new_id(), "title": title[:80], "blurb": "A topic you started.", "custom": True, "children": []}
    S.maps.insert(0, node)
    S.root_id = S.selected = node["id"]
    S.open.add(node["id"])
    S.new_topic = ""
    if brancher.engines():
        S.pending_grow = node["id"]


def on_expand_all() -> None:
    def walk(n):
        if n.get("children"):
            S.open.add(n["id"])
            for c in n["children"]:
                walk(c)
    walk(root())


def on_fold_all() -> None:
    def walk(n):
        S.open.discard(n["id"])
        for c in n.get("children") or []:
            walk(c)
    walk(root())
    S.open.add(root()["id"])
    S.selected = root()["id"]


def on_delete_map() -> None:
    if len(S.maps) < 2:
        return
    S.maps = [m for m in S.maps if m["id"] != S.root_id]
    S.root_id = S.selected = S.maps[0]["id"]


def do_grow(node_id: str) -> None:
    path = find_path(root(), node_id)
    if not path:
        return
    node = path[-1]
    existing = [c["title"] for c in node.get("children") or []]
    try:
        with st.spinner(f"Growing branches for “{node['title']}”…"):
            r, engine = brancher.branch([n["title"] for n in path], existing)
        if r["summary"] and not node.get("summary"):
            node["summary"] = r["summary"]
        node.setdefault("children", []).extend(
            {"id": new_id(), "title": s["title"], "blurb": s["blurb"], "children": []} for s in r["subtopics"])
        S.open.add(node_id)
        S.last_engine = engine
    except brancher.BranchError as e:
        S.error = str(e)
    except Exception as e:  # noqa: BLE001
        S.error = f"Couldn't grow branches this time ({type(e).__name__}). Try again or add one by hand."


# Run a queued grow before drawing, so the new branches show on this run.
if S.pending_grow:
    gid, S.pending_grow = S.pending_grow, None
    do_grow(gid)

# ---------------------------------------------------------------- export helpers
def to_markdown(n: dict, depth: int = 0) -> str:
    line = f"{'  ' * depth}- **{n['title']}**" + (f": {n['blurb']}" if n.get("blurb") else "")
    return "\n".join([line] + [to_markdown(c, depth + 1) for c in n.get("children") or []])


def to_dot(n: dict) -> str:
    lit = {x["id"] for x in selected_path()}
    lines = ['digraph G { rankdir=LR; node [shape=box, style="rounded,filled", fontname="Helvetica", fontsize=11];']

    def walk(x):
        fill = "#fde68a" if x["id"] in lit else "#f3f4f6"
        label = x["title"].replace('"', "'")
        lines.append(f'"{x["id"]}" [label="{label}", fillcolor="{fill}"];')
        if x["id"] in S.open:
            for c in x.get("children") or []:
                color = "#f59e0b" if c["id"] in lit and x["id"] in lit else "#9ca3af"
                lines.append(f'"{x["id"]}" -> "{c["id"]}" [color="{color}"];')
                walk(c)
    walk(n)
    lines.append("}")
    return "\n".join(lines)


# ---------------------------------------------------------------- sidebar
with st.sidebar:
    st.title("🌳 Project Infomap")
    st.caption("A mind map that expands as you go.")

    if not brancher.key_from_server():
        st.text_input("Your Anthropic API key (optional)", key="user_api_key", type="password",
                      help="Used only in this browser tab to grow branches with Claude. "
                           "Not saved anywhere.")
    avail = brancher.engines()
    if "claude" in avail:
        st.success(f"Branches by **Claude** (`{brancher.claude_model()}`)", icon="✨")
    elif "ollama" in avail:
        st.info(f"Branches by local **Ollama** (`{brancher.ollama_model()}`)", icon="💻")
    else:
        st.warning("No AI set up: starter trees and adding by hand still work. "
                   "Add an Anthropic API key to grow branches.", icon="✋")
    if len(avail) > 1:
        st.caption("Fallback: " + " → ".join(avail) + " → by hand")

    st.text_input("Start a new tree", key="new_topic", placeholder="e.g. Black holes",
                  on_change=on_new_topic)
    st.button("Start tree", on_click=on_new_topic, width="stretch")

    st.divider()
    ids = [m["id"] for m in S.maps]
    labels, seen = [], {}
    for m in S.maps:  # unique labels, even if two trees share a title
        seen[m["title"]] = seen.get(m["title"], 0) + 1
        labels.append(m["title"] + (f" ({seen[m['title']]})" if seen[m["title"]] > 1 else ""))
    label = st.selectbox("Your trees", labels, index=ids.index(root()["id"]), key=f"pick-{root()['id']}")
    pick = ids[labels.index(label)]
    if pick != root()["id"]:
        S.root_id = S.selected = pick
        S.open.add(pick)
        S.error = None
        st.rerun()
    c1, c2 = st.columns(2)
    c1.button("Expand all", on_click=on_expand_all, width="stretch")
    c2.button("Fold all", on_click=on_fold_all, width="stretch")

    st.divider()
    st.download_button("⬇ Tree as Markdown", f"# {root()['title']}\n\n{to_markdown(root())}\n",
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

    with st.expander("Danger zone"):
        st.button("Delete this tree", on_click=on_delete_map, disabled=len(S.maps) < 2,
                  width="stretch")
        st.button("Reset to starter trees", on_click=init_state, width="stretch")

# ---------------------------------------------------------------- main
r = root()
path = selected_path()
lit = {n["id"] for n in path}
sel = path[-1]

st.markdown(f"<div class='crumbs'>{' › '.join(n['title'] for n in path)}</div>", unsafe_allow_html=True)
st.caption(f"{count_shown(r)} of {count(r)} cards showing")

if S.error:
    st.error(S.error)
if S.undo:
    u1, u2 = st.columns([4, 1])
    u1.info(f"Removed “{S.undo['node']['title']}”.")
    u2.button("↩ Undo", on_click=on_restore, width="stretch")

tree_col, detail_col = st.columns([3, 2], gap="large")


def draw(node: dict, depth: int = 0) -> None:
    kids = node.get("children") or []
    is_open = node["id"] in S.open
    arrow = "▾" if is_open and kids else ("▸" if kids else "•")
    label = f"{arrow} {node['title']}" + (f"  ({len(kids)})" if kids and not is_open else "")
    indent = min(depth * 0.045, 0.45)
    cols = st.columns([indent, 1 - indent]) if depth else [None, st.container()]
    with cols[1]:
        st.button(label, key=f"n-{node['id']}", on_click=on_tap, args=(node["id"],),
                  type="primary" if node["id"] in lit else "secondary", width="stretch",
                  help=node.get("blurb") or None)
    if is_open:
        for c in kids:
            draw(c, depth + 1)


with tree_col:
    tab_tree, tab_map = st.tabs(["🌿 Tree", "🗺 Map view"])
    with tab_tree:
        with st.container(key="tree"):
            draw(r)
    with tab_map:
        st.graphviz_chart(to_dot(r), width="stretch")
        st.caption("Shows the open branches. The yellow path leads to the selected card.")

with detail_col:
    with st.container(border=True):
        st.subheader(sel["title"])
        if sel.get("blurb"):
            st.markdown(f"<div class='blurb'>{sel['blurb']}</div>", unsafe_allow_html=True)
        if sel.get("summary"):
            st.write(sel["summary"])

        kids = sel.get("children") or []
        st.caption(f"{len(kids)} branch{'es' if len(kids) != 1 else ''}")

        st.button("✨ Grow more branches" if kids else "✨ Grow branches", on_click=on_grow,
                  args=(sel["id"],), disabled=not brancher.engines(), type="primary",
                  width="stretch")
        if S.last_engine:
            st.caption(f"Last branches written by {S.last_engine}.")

        add_key = f"add-{sel['id']}"
        st.text_input("Add a subtopic by hand", key=add_key, placeholder="Type and press Enter",
                      on_change=on_add, args=(sel["id"], add_key))

        if len(path) > 1:
            st.button("× Remove this card", on_click=on_remove, args=(sel["id"],),
                      width="stretch")
