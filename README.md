# Branchout

A card-based topic explorer built with Angular. Pick a topic and tap a card to branch it out into subtopics, then keep branching into sub-subtopics. The whole hierarchy stays on screen as a tree, like a mind map.

**Live app:** https://regyap.github.io/branchout/

## Features
- Tree view that grows left to right; tap a card to branch it out, tap again to fold it
- Yellow path from the root to the selected card
- Several branches open at once, with Expand all / Fold all
- Add your own subtopics (+) or remove cards (×, with Undo)
- Built-in starter trees: The ocean, Kubernetes, Coffee
- Start a new tree from any topic
- Everything saves in your browser (localStorage)
- "Grow branches" asks Claude for new subtopics when the app runs as a Claude artifact. On GitHub Pages you add branches by hand (see below to plug in your own AI)

## Run locally
```bash
npm install
npx ng serve      # http://localhost:4200
npx ng build      # output: dist/topic-tree/browser
```

## Deploy
Every push to `main` builds the app and deploys it to GitHub Pages through `.github/workflows/deploy.yml`.

## Project layout
| File | What it does |
| --- | --- |
| `src/app/app.ts` | Tree state: open/fold, selection, add/remove/undo, saving |
| `src/app/app.html` | Recursive tree template and header |
| `src/app/topics.ts` | Starter trees |
| `src/app/brancher.ts` | Generates subtopics with AI |
| `src/styles.css` | All styling, including the CSS tree connectors |

## Using your own AI for "Grow branches"
`Brancher.branch(path, existing)` must return `{ summary, subtopics: [{ title, blurb }] }`. To use it outside Claude, replace its body with a call to your own backend endpoint (keep API keys on a server, never in the browser), and set `available` to `true`.

Built with Angular 22 (standalone components, signals, zoneless).
