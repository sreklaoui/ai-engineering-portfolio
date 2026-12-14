# AI engineering portfolio

Applied AI projects, each one independent: its own package, its own hexagon, its own evals and
deploy. The portfolio index at https://sreklaoui.github.io/portfolio/ links each project's page,
published from this repo by GitHub Pages under https://sreklaoui.github.io/ai-engineering-portfolio/.

| Command | What it does |
|---------|--------------|
| `make up` | the main site, the project pages and the APIs, locally on http://localhost:8000 |
| `make eval` / `make eval-llm` | run an eval over a project's gold set; commit `evals/runs/` to publish it |
| `make pages` | build exactly what GitHub Pages will publish, into `_site/` |

Every project is built around its eval: an answer key, a grader that is itself tested, a dumb
baseline first, and every run kept. Each one has an `evals/` folder that starts with what is
measured and why — for example [01's](01-document-intelligence/evals/).

| # | Project | Folder | Status |
|---|---------|--------|--------|
| 01 | Contract field extraction (CUAD) | [`01-document-intelligence`](01-document-intelligence) · [page](https://sreklaoui.github.io/ai-engineering-portfolio/01-document-intelligence/) | baseline 0.554, gpt-oss-120b 0.720 |
| 02 | Enterprise search | – | planned |
| 03 | Conversation intelligence | – | planned |
| 04 | Sovereign AI | – | planned |
| 05 | Autonomous agent | – | planned |
| 06 | Targeted project | – | planned |

Shared rules: eval before features, a dumb baseline first, every decision logged with the
number that justified it, cost and latency always measured.
