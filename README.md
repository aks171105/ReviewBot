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

## Current evidence

ReviewBot 0.1.0 generated four suggestions across 12 live Gemini dry runs on public psf/requests PRs. Nine additional candidates were excluded before generation. With AI-assisted evidence summaries, the developer judged one correct (25%), two incorrect (50%), zero hallucinated and one inconclusive (25%). The original validator rejected all four, including one genuine issue. Verified precision is undefined. Version 0.1.1 routes matching multiline evidence to human review when other checks allow. These results predate that change. No external tests ran or comments were posted. GitHub Actions execution remains unverified. See [evaluation](docs/evaluation.md).

Start with [Windows setup, free tier, Actions and troubleshooting](docs/setup.md). Read [security](docs/security.md) before enabling reviews. See [architecture](docs/architecture.md), [limitations](docs/limitations.md), [learning guide](docs/learning-guide.md), [demo cases](demo/README.md), [audit](PROJECT_AUDIT.md) and [verification ledger](DEVELOPMENT_STATUS.md).

## Local verification snapshot

22 tests passed and two opt-in live tests were skipped. Statement coverage of reviewbot was 88.66%. Ruff passed. The initial Bandit scan reported low-severity subprocess warnings. See DEVELOPMENT_STATUS.md for scope and commands. Artifact-backed inline promotion currently covers demo/pricing.py only.
