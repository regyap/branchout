# Project Infomap, Streamlit edition 🌳

The same tap-to-branch mind map as the Angular app, as a Python Streamlit app.

It looks the same too: `mindmap/index.html` is a small custom Streamlit component that draws the
cobalt canvas, index cards and branch lines with the Angular app's CSS. It only reports taps;
`app.py` keeps the trees and calls Claude, then redraws. Settings (API key, export/import) are in
the sidebar (» at the top left).

## Run locally
```bash
cd streamlit_app
python -m venv .venv && source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -r requirements.txt
cp .streamlit/secrets.toml.example .streamlit/secrets.toml   # then paste your ANTHROPIC_API_KEY
streamlit run app.py      # http://localhost:8501
```
No key? It still runs: the starter trees, adding by hand, export and import all work.

## Live on GitHub Pages
**▶ [regyap.github.io/branchout/streamlit/](https://regyap.github.io/branchout/streamlit/)**

GitHub Pages only serves static files, so this build uses [stlite](https://github.com/whitphx/stlite): Streamlit compiled to WebAssembly (Pyodide), running entirely in the visitor's browser. `index.html` loads stlite from a CDN and mounts `app.py`, `brancher.py` and `topics.py`. The deploy workflow copies these four files into `/streamlit/` next to the Angular app.

- First load takes ~10–20 s while Python downloads; after that it's cached.
- There's no server to hide a key, so visitors paste **their own** Anthropic API key in the sidebar. It stays in their tab and goes straight to Anthropic.
- Ollama is skipped in the browser build.

## How branches are generated
| Order | Engine | When |
|---|---|---|
| 1 | Claude via the Anthropic API (`ANTHROPIC_API_KEY` in secrets, or a key typed into the sidebar; model `ANTHROPIC_MODEL`, default `claude-haiku-4-5`) | A key is set |
| 2 | Local Ollama (`OLLAMA_HOST`, `OLLAMA_MODEL`, default `qwen2.5:0.5b`) | Ollama is running (server only) |
| 3 | Wikipedia (free, no key): an article's sections become branches, sub-sections the next level, then related articles, so it keeps going deeper | Always, as the fallback |

When run on a server, a key in st.secrets never reaches the browser.

## Deploy on Streamlit Community Cloud
1. share.streamlit.io → New app → repo `regyap/branchout`, branch `main`, main file `streamlit_app/app.py`.
2. App settings → Secrets → paste `ANTHROPIC_API_KEY = "sk-ant-..."`.

## Notes
- Trees live in the session. Use **Save all trees (JSON)** / **Load trees** in the sidebar to keep them.
- **Map view** draws the open branches as a graph with the selected path in yellow.
- `.streamlit/secrets.toml` is git-ignored here; never commit a real key.
