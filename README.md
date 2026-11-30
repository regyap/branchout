# Project Infomap 🌳

> **▶ Live demo: [regyap.github.io/Project-Infomap](https://regyap.github.io/Project-Infomap/)**
> &nbsp;·&nbsp; Claude version: [Infomap on Claude](https://claude.ai/artifact/D4PNBbWfF1sS5bri75bX6C)

**A mind-map app that expands as you go.** Start from any topic and tap a card to branch it into subtopics, then keep branching into sub-subtopics. New branches are written by **Claude**. When Claude isn't available, the app falls back to **small open models that run offline in your browser**.

![Angular](https://img.shields.io/badge/Angular-22-DD0031?logo=angular&logoColor=white)
![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)
![Claude](https://img.shields.io/badge/AI-Claude-D97757)
![WebLLM](https://img.shields.io/badge/Offline-WebLLM%20%2B%20WebGPU-6E56CF)
![GitHub Pages](https://img.shields.io/badge/Deploy-GitHub%20Pages-222?logo=github)

---

## ✨ Features
- Tree that grows left to right: tap a card to branch it out, tap again to fold it
- A yellow path from the root to the card you selected, so you never get lost
- Several branches open at once, with Expand all / Fold all
- Add your own subtopics (+) or remove cards (×, with Undo)
- Built-in starter trees (The ocean, Kubernetes, Coffee) that work with no AI at all
- Start a new tree from any topic
- Everything is saved in your browser (localStorage). No account, no backend.

## 🤖 How branches are generated (with fallbacks)

| Order | Engine | Where it runs | When it's used |
|---|---|---|---|
| 1 | **Claude** (quick tier) | Anthropic, through the Claude artifact runtime | When the app runs inside Claude |
| 2 | **Qwen2.5 0.5B Instruct** (`Qwen2.5-0.5B-Instruct-q4f16_1-MLC`, ~0.4 GB) | **Offline, in your browser** with WebLLM + WebGPU | Claude isn't available or fails |
| 3 | **Llama 3.2 1B Instruct** (`Llama-3.2-1B-Instruct-q4f16_1-MLC`, ~0.9 GB) | **Offline, in your browser** with WebLLM + WebGPU | Qwen can't load on this device |
| 4 | **You** | — | No WebGPU: the starter trees plus adding branches by hand still work |

- If the GPU doesn't support 16-bit shaders, the app automatically uses the `q4f32_1` builds of the same models.
- An offline model is only downloaded the first time you press **Grow branches** without Claude. After that the browser caches it, and nothing you type leaves your device.
- WebLLM is lazy-loaded as its own chunk, so the app itself stays around 155 kB.

All the logic lives in [`src/app/brancher.ts`](src/app/brancher.ts). Every engine gets the same prompt and returns the same JSON shape:
`{ summary, subtopics: [{ title, blurb }] }`.

---

## 🧠 My thinking process

*These are my own notes on how I got here, written the way I actually thought about it.*

**1. What was I trying to fix?**
When I learn something new, like Kubernetes for CKA, I keep falling into rabbit holes: one topic leads to five more, and I lose track of where I started. Notes and docs are linear, but learning isn't. I wanted something that **shows the whole path**, so I can go deep and still see how I got there.

**2. Why a mind map and not a chatbot?**
A chatbot gives you a wall of text, and then the context is gone. A tree keeps the **structure**: every answer is a node you can come back to, fold away or branch from again. The AI is just the thing that *grows* the tree. The tree itself is the product.

**3. Why cards that expand "as you go"?**
I didn't want to generate a huge map upfront. That's slow and costly, and most of it would never get read. Generating branches **only when you tap** keeps it fast and cheap, and it feels like exploring rather than reading.

**4. Then I asked: what happens when the AI isn't there?**
This is the infra part of my brain talking 😅. I don't like single points of failure. If Claude is down, rate-limited, or the app is opened outside Claude, it shouldn't just break. So I built it in layers:
- Claude first, for the best quality
- Then a small model **running in the browser**: no server, no API key to leak, and it still works offline
- Then a bigger in-browser model in case the small one can't load
- And if there's no GPU at all, the app still works by hand

It's the same idea as graceful degradation and failover in a real system, just applied to a frontend.

**5. Why in-browser models instead of my own backend?**
A backend means hosting costs, keeping API keys secret, and something else to keep alive. With WebLLM, the user's own GPU does the work and GitHub Pages hosts a static site for free. For a side project that I want to stay up without babysitting it, that trade-off made sense.

**6. Why those two models?**
I wanted the **smallest download that can still follow a JSON format**. Qwen2.5 0.5B is tiny and good at structured output. Llama 3.2 1B is about twice the size but more reliable, so it's the backup. Anything bigger would be too heavy to download in a browser.

---

## 📝 Design decisions (my notes)

| Decision | What I chose | Why |
|---|---|---|
| Framework | **Angular 22** | See the comparison below. Recursive components, built-in DI and a strict structure suit a tree app. |
| State | **Signals** (`signal`, `computed`) | Only the branch that changed re-renders. No RxJS needed for UI state. |
| Change detection | **Zoneless** | Less runtime overhead, and it's the modern Angular default. |
| Components | **Standalone**, no NgModules | Less boilerplate, easier to read. |
| Templates | `@if` / `@for` with `track` | Cleaner than `*ngIf`/`*ngFor`, and `track` stops the whole tree re-rendering. |
| Tree rendering | Recursive `ng-template` | One template draws any depth. |
| AI access | One `Brancher` service with a fallback chain | The UI doesn't care which model answered. Swapping models is one file. |
| Offline AI | **WebLLM + WebGPU**, lazy-loaded | No backend and no API keys in the browser, and it works offline after the first load. |
| Storage | **localStorage** | No accounts or database needed for a personal learning tool. |
| Hosting | **GitHub Pages** via GitHub Actions | Free and static, and it deploys on every push to `main`. |
| Base href | `./` (relative) | The app keeps working if the repo or URL path changes. |

## ⚖️ Angular vs the alternatives (why I picked Angular)

Angular isn't a programming language. It's a **framework** written in **TypeScript**, so the fair comparison is with other front-end frameworks.

| | **Angular** | **React** | **Vue** | **Streamlit** |
|---|---|---|---|---|
| What it is | Full framework | UI library | Progressive framework | Python app framework |
| Language | TypeScript | JS / TS (JSX) | JS / TS | Python |
| Batteries included | Router, forms, HTTP, DI, CLI, testing | Pick your own | Some (router, Pinia) | Widgets only |
| Structure | Opinionated, consistent | Flexible, varies per project | In between | Script top to bottom |
| Reactivity | Signals, zoneless | Hooks, re-renders | Refs / reactivity | Re-runs the whole script |
| Good for | Structured apps, enterprise teams | Huge ecosystem, fast prototyping | Small to mid apps, gentle learning curve | Data apps and dashboards |
| Fit for this app | ✅ Recursive trees, DI, signals | ✅ Would work just as well | ✅ Would work | ❌ A full re-run on each tap feels laggy for a tree UI |

**Why I picked Angular:**
- A tree of cards maps naturally onto a recursive Angular component, and signals keep updates targeted.
- The `Brancher` service with dependency injection makes the AI fallback chain easy to swap and test.
- It's strict and consistent, which forces good habits. Angular is also common in enterprise and government projects, so it's a useful skill for me to show.
- Honestly, React would also have worked. I chose Angular partly **to learn it properly**.

**Why not Streamlit (which I used for my About Me page)?** Streamlit re-runs the whole Python script on every interaction. That's great for dashboards, but it's not right for a UI where you tap nodes constantly. It would also need a server, whereas Angular here is fully static.

---

## 🚀 Run locally
```bash
npm install
npx ng serve      # http://localhost:4200
npx ng build      # output: dist/topic-tree/browser
```
To try the offline models locally, use a browser with WebGPU (recent Chrome or Edge).

## 🌐 Deploy
Every push to `main` builds the app and deploys it to GitHub Pages through [`.github/workflows/deploy.yml`](.github/workflows/deploy.yml).

## 📁 Project layout
| File | What it does |
| --- | --- |
| `src/app/app.ts` | Tree state: open/fold, selection, add/remove/undo, saving |
| `src/app/app.html` | Recursive tree template, header and engine status |
| `src/app/brancher.ts` | AI fallback chain: Claude → Qwen2.5 0.5B → Llama 3.2 1B → manual |
| `src/app/topics.ts` | Starter trees |
| `src/styles.css` | All styling, including the CSS tree connectors |

## 🔭 What I'd do next
- An optional "bring your own API key" mode (kept server-side) for people who want Claude outside the artifact
- Export a tree as Markdown or an image
- Shareable tree links

---
Made by [Regine](https://github.com/regyap) 🐾
