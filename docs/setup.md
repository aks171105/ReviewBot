# Windows 11 setup

1. Open the ReviewBot folder in Cursor. Open Terminal → New Terminal. Run `py -3.12 --version`, `git --version`, and `gh --version`. The GitHub CLI is optional for public reads.
2. Follow the README quick start. If .venv exists, skip creation. For short commands run `$env:Path = "$PWD\.venv\Scripts;$env:Path"` in this terminal. Run `python -m pip check`. No PowerShell policy change is required.
3. Check `Test-Path -LiteralPath .env`. Never display or commit its contents. Use a local editor to restore the existing file if missing. Use GEMINI_API_KEY and optionally GEMINI_MODEL and GITHUB_TOKEN. Prefer a read-only GitHub token. Keep local secrets outside shared sync folders where possible. The CLI reads only the project .env locally. Existing process values win.
4. Check [Google pricing](https://aistudio.google.com/docs/pricing) and [models](https://ai.google.dev/gemini-api/docs/models). Use an unbilled project with free quota. Google lists free standard text input and output for the model in config/free_tier_models.json. The catalog is a snapshot. Stop if billing is enabled, free quota is unavailable or terms prohibit sharing. The SDK cannot guarantee an unbilled account. Never add billing. Only after confirming, run the following for a small toy prompt.

```powershell
$env:REVIEWBOT_FREE_TIER = "confirmed"
$env:LIVE_GEMINI = "yes"
python -m pytest tests/integration/test_gemini.py -q -rs
Remove-Item Env:LIVE_GEMINI
```

A skipped test means no verification. For an authorized public PR omit --static-only. Local and private input also needs REVIEWBOT_ALLOW_PRIVATE=yes after explicit permission. Free-tier content may be used by Google to improve products. Check usage conditions before sending code.

## GitHub setup after owner approval

No remote setup is automatic. If original history exists, restore it first. Otherwise initialize a local main branch with git init -b main, inspect git status and git check-ignore .env, then review and commit the intended project files. Only after approval create a demo repository and push the baseline. Use standard Linux runners and disable paid overages. Check free minutes and artifact storage before enabling workflows.

Put both review workflows and action.yml on the default branch. Restrict branch writers. Configure the reviewbot-trusted environment with default-branch-only deployment protection and a reviewer when available. Store REVIEWBOT_GEMINI_KEY as an environment secret. Under Settings → Secrets and variables → Actions → Variables set REVIEWBOT_ENABLED=true, REVIEWBOT_DEMO=true only for this demo, REVIEWBOT_FREE_TIER=confirmed after the checks, and optionally GEMINI_MODEL. Leave REVIEWBOT_PUBLISH_REPO unset. As repository owner, open an approved same-repository PR from a demo/ branch and inspect CI, ReviewBot analysis and ReviewBot trusted review. Download evidence and review-report. Verify base/head, test totals, provider and message contents.

For an explicitly approved publishing trial only, set REVIEWBOT_PUBLISH_REPO to the exact OWNER/REPO of your controlled demo and trigger a new review. This enables future automatic comments there. Clear the variable after the trial. For manual use set the same environment variable and a scoped token and run `python -m reviewbot.main --repo OWNER/REPO --pr 1 --analysis reports/analysis.json --publish`. Never target external repositories. A new review is COMMENT only. Inspect the actual PR, rerun and verify no duplicate.

For reuse invoke the composite at OWNER/ReviewBot@FULL_TRUSTED_SHA in a trusted Python 3.12 Linux job. Pass repository, pr, model, analysis (absolute path), threshold, min-confidence, max-files, max-suggestions and dry-run. Supply the trusted workflow environment variables. The caller must separately produce matching evidence and isolate PR tests.

## Troubleshooting

* missing_key or consent_required means no model request. Check the working directory and variable names without printing credentials.
* Quota exhaustion stops generation. Wait for replenishment. GitHub rate limits likewise require waiting or using an authorized read token.
* A stale revision requires collecting fresh evidence. Missing PR association, fork or wrong base can skip the trusted job.
* For Windows cache permissions use ruff check --no-cache . and a fresh output directory. An infrastructure failure or no tests prevents verification. Do not reuse an old JUnit file.
* If installation fails on another OS, verify each pinned wheel against the active interpreter. Linux CI has passed on main.
