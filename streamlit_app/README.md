# Project Infomap, Streamlit edition 🌳

The same tap-to-branch mind map as the Angular app, as a Python Streamlit app.

## Run locally
```bash
cd streamlit_app
python -m venv .venv && source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -r requirements.txt
cp .streamlit/secrets.toml.example .streamlit/secrets.toml   # then paste your ANTHROPIC_API_KEY
streamlit run app.py      # http://localhost:8501
```
No key? It still runs: the starter trees, adding by hand, export and import all work.

## How branches are generated
| Order | Engine | When |
|---|---|---|
| 1 | Claude via the Anthropic API (`ANTHROPIC_API_KEY`, model `ANTHROPIC_MODEL`, default `claude-haiku-4-5`) | A key is set |
| 2 | Local Ollama (`OLLAMA_HOST`, `OLLAMA_MODEL`, default `qwen2.5:0.5b`) | Ollama is running |
| 3 | You | Neither is available |

The key stays on the server (st.secrets), never in the browser.

## Deploy on Streamlit Community Cloud
1. share.streamlit.io → New app → repo `regyap/branchout`, branch `main`, main file `streamlit_app/app.py`.
2. App settings → Secrets → paste `ANTHROPIC_API_KEY = "sk-ant-..."`.

## Notes
- Trees live in the session. Use **Save all trees (JSON)** / **Load trees** in the sidebar to keep them.
- **Map view** draws the open branches as a graph with the selected path in yellow.
- `.streamlit/secrets.toml` is git-ignored here; never commit a real key.
