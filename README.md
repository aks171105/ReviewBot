# ReviewBot — AI-Assisted Code Review Tool

ReviewBot checks Python pull requests. A plausible model comment can cite a missing line or misinterpret a passing test. ReviewBot checks the cited source, diagnostic and test state before considering an inline comment. Its local demo works offline.

```mermaid
flowchart TD
  PR[Same-repository PR] --> A[Read-only runner]
  A --> B[Base and head static analysis]
  A --> C[Approved demo pytest suite]
  B --> D[Evidence JSON]
  C --> D
  D --> E[Trusted workflow on default branch]
  E --> F[Fetch PR again and recompute diagnostics]
  F --> G[Gemini structured output]
  G --> H[Schema and evidence checks]
  H --> I[Verified inline comments]
  H --> J[Human review summary]
  H --> K[Local rejection reasons]
  I --> L[Developer annotations]
  J --> L
  K --> L
  L --> M[CSV JSON and Markdown metrics]
```

## Quick start on Windows

Open this folder in Cursor and use its PowerShell terminal.

```powershell
py -3.12 -m venv .venv  # only for a new installation
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m reviewbot.demo
.\.venv\Scripts\python.exe -m pytest --cov=reviewbot --cov-report=term-missing
.\.venv\Scripts\ruff.exe check --no-cache .
```

Inspect reports/mock.json. The offline demo adds an unused import in memory, runs real tools and supplies three mock claims. An illustrative inline result is **VERIFIED · low** with Ruff F401, the unused import, its source line and removal advice. No remote calls occur in this demo.

## CLI

```powershell
python -m reviewbot.main --repo psf/requests --pr 7671 --static-only --dry-run
python -m reviewbot.main --local-diff --base main --head HEAD
python -m reviewbot.main --repo OWNER/REPO --pr 1 --dry-run --analysis reports/analysis.json
```

Use the virtual environment interpreter above if Python on PATH differs. Dry-run suppresses posting. Use --static-only to also prevent model calls. Local diff needs committed revisions. Output defaults to reports/review.json and reports/analysis.json. Use --output for a fresh directory per PR. Missing tests keep suggestions in the human queue.

## How to interpret results

The Python 3.12 CLI uses Requests, python-dotenv, Pydantic, google-genai, Ruff, Bandit, AST, pytest, defusedxml and pytest-cov. Static checks compare selected base and head files. A new exact diagnostic contributes 40 points, code 20, reliable added line 10, completed tests 10 and model confidence up to 10. A score of 75 alone cannot promote a claim. Verification also requires confidence at least 0.65, successful analyzers, passing tests and the exact diagnostic template. A human must check broader claims and possible regressions. Scores are heuristics.

## Evaluation results

In a pilot across **20 GitHub pull requests**, Gemini generated **11 suggestions**. The developer reviewed the evidence with AI assistance and approved all 11 labels. Of those suggestions, **7 were correct (63.64%)**, **2 were incorrect (18.18%)** and **2 were inconclusive (18.18%)**. None were labeled hallucinated.

|Sample|PRs|Suggestions|Correct|Incorrect or hallucinated|Inconclusive|
|---|---:|---:|---:|---:|---:|
|Public Requests PRs (v0.1.0)|12|4|1|2|1|
|Controlled demos (v0.1.1)|8|7|6|0|1|
|**Combined**|20|11|7|2|2|

Both inline comments were judged correct. The validator also rejected two correct suggestions. With only two posted comments and different versions across samples, this pilot cannot establish general accuracy. Acceptance here means the developer judged a finding correct, regardless of whether anyone applied the suggested fix.

[Final evaluation report](docs/evaluation-results.md) ? [Evaluation method](docs/evaluation.md)

## Live GitHub Actions demo

[Main CI](https://github.com/aks171105/ReviewBot/actions/runs/52357359093) passed on a standard Linux runner. The following eight controlled PRs used Gemini, Ruff, Bandit, AST checks and a fixed pytest suite. These are seeded examples, separate from the external pilot. The links point to the first trusted run per PR.

|Controlled PR|Candidate tests|Review outcome|
|---|---|---|
|[#1 Unused import](https://github.com/aks171105/ReviewBot/pull/1)|4 passed|[Verified inline](https://github.com/aks171105/ReviewBot/actions/runs/52357683245)|
|[#2 Boundary](https://github.com/aks171105/ReviewBot/pull/2)|1 failed|[Human review](https://github.com/aks171105/ReviewBot/actions/runs/52357982761)|
|[#3 Validation](https://github.com/aks171105/ReviewBot/pull/3)|1 failed|[Human review](https://github.com/aks171105/ReviewBot/actions/runs/52357945735)|
|[#4 Regression](https://github.com/aks171105/ReviewBot/pull/4)|2 failed|[Human review](https://github.com/aks171105/ReviewBot/actions/runs/52357970039)|
|[#5 Empty input](https://github.com/aks171105/ReviewBot/pull/5)|4 passed|[Rejected evidence mismatch](https://github.com/aks171105/ReviewBot/actions/runs/52357983519)|
|[#6 Simulated token](https://github.com/aks171105/ReviewBot/pull/6)|4 passed|[Human review](https://github.com/aks171105/ReviewBot/actions/runs/52358044503)|
|[#7 Resource handling](https://github.com/aks171105/ReviewBot/pull/7)|4 passed|[Verified inline](https://github.com/aks171105/ReviewBot/actions/runs/52358005622)|
|[#8 Clean refactor](https://github.com/aks171105/ReviewBot/pull/8)|4 passed|[No suggestions](https://github.com/aks171105/ReviewBot/actions/runs/52358075805)|

Inspect the [unused import](https://github.com/aks171105/ReviewBot/pull/1#discussion_r5077348642) and [resource handling](https://github.com/aks171105/ReviewBot/pull/7#discussion_r5077365927) inline comments. A second trusted run on #1 left one review and one inline comment. Separate CI checks intentionally flag the defects on #1 through #4. Do not merge these branches.

Start with [Windows setup, free tier, Actions and troubleshooting](docs/setup.md). Read [security](docs/security.md) before enabling reviews. See [architecture](docs/architecture.md), [limitations](docs/limitations.md), [learning guide](docs/learning-guide.md), [demo cases](demo/README.md), [audit](PROJECT_AUDIT.md) and [verification ledger](DEVELOPMENT_STATUS.md).

## Local verification snapshot

22 tests passed and two opt-in live tests were skipped. Statement coverage of reviewbot was 88.66%. Ruff passed. The initial Bandit scan reported low-severity subprocess warnings. See DEVELOPMENT_STATUS.md for scope and commands. Artifact-backed inline promotion currently covers demo/pricing.py only.
