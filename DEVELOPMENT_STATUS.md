# Implementation plan and evidence ledger

|Phase|Work and exit check|Current status|
|---|---|---|
|1|Audit existing workspace and pin installed dependencies|Implemented|
|2|Harden REST client and settings, exercise a public PR|Integration tested|
|3|Validate diff line mapping against head contents|Unit tested|
|4|Compare isolated base and head diagnostics|Integration tested|
|5|Run controlled pytest and inspect JUnit|Integration tested|
|6|Check provider schema offline and call Gemini with authorized free account|Unit tested|
|7|Gate suggestions on exact diagnostics and test state, test three outcomes|Unit tested|
|8|Dry run CLI and mock stale and duplicate reviews|Integration tested|
|9|Separate read-only tests from trusted workflow and validate YAML|Implemented|
|10|Measure package coverage and lint|Integration tested|
|11|Create local demo then obtain approval for remote PR and inspect Actions|Blocked|
|12|Freeze real sample and obtain developer judgments|Blocked|
|13|Export metrics and document observed limitations|Blocked|

Statuses progress through Not started, Implemented, Unit tested, Integration tested and Live verified. Blocked indicates an unmet dependency. Acceptance metrics remain NOT YET MEASURED.

## Takeover verification

1. PROJECT_AUDIT.md records the initial inventory. git status found no repository. Python 3.12.0, Git 2.56.1 and gh 2.108.0 were available. python -m pip check passed with requirements.txt and defusedxml installed.
2. github_client and config were hardened. Public GitHub REST reads succeeded for psf/requests #7671 after a 404 on #6000. No writes. Anonymous collection later reached the API limit.
3. diff_parser and pipeline check hunk consistency, selection, path safety and head text. Synthetic rename, deletion, malformed hunk and header-like lines are covered in tests/test_review.py.
4. python -m reviewbot.main --repo psf/requests --pr 7671 --static-only --dry-run --output reports/7671 reviewed two files in the takeover run. reports/7671/analysis.json recorded 18 Ruff, zero Bandit and three AST findings across selected source, including existing issues. These are tool results only. External pytest was unavailable.
5. python -m pytest demo -q passed four tests. tests/integration/test_local.py exercised a seeded age-65 regression with one failure, missing tests, XML protections and an offline smoke run. controlled and pytest_runner use fixed commands.
6. providers, prompt and models were exercised using mock transport. The SDK configuration constructed locally. Free text pricing was checked on the Google AI Studio pricing page. Live API verification awaits the missing key and confirmation of disabled billing.
7. python -m reviewbot.demo produced reports/mock.json with one example per classification. validation and publish tests check confidence, evidence IDs, duplicates and stale requests. No model performance is inferred.
8. main and pipeline ran against GitHub in read-only mode. tests/integration/test_workflow.py exercised real analysis, controlled pytest and artifact handoff with mocked GitHub and model calls, including a changed digest. Local Git history mode has no real workspace revisions for a live trial.
9. action.yml and three workflows parse with yaml.safe_load. References checked using git ls-remote. No Actions run or Linux installation verified.
10. python -m pytest -q --cov=reviewbot --cov-report=term --cov-fail-under=85 --junitxml=reports/tests.xml passed 17 with two opt-in live tests skipped, 88.64% statement coverage for reviewbot. ruff check --no-cache . and ruff format --no-cache --check . passed. bandit -q -r reviewbot evaluation -f json -o reports/bandit.json reported three B404 and four B603, all LOW. See docs/security.md.
11. demo/README.md documents eight cases. Remote setup, execution and publishing await explicit owner approval and credentials.
12. evaluation/external.csv contains four candidates. python -m evaluation.evaluate generated empty worksheets and unmeasured rates. tests/test_evaluation.py verified approval and orphan handling using temporary fixtures. Resume selection after rate reset. Real generation and developer annotations remain outstanding.
13. README.md and docs contain the setup and reproduction steps. Final acceptance requires live generation, inspected Actions output, an approved demo comment and actual approved labels. No paid resources or Git history were created.

## External pilot update (supersedes earlier live status)

User demonstrated live Gemini connectivity. Twelve externally sourced dry-run reviews completed using Gemini, with nine additional static-only exclusions. The developer approved four AI-assisted judgments. See docs/evaluation.md and local evaluation/data/report.md. No PR tests ran on external code. Controlled PR creation and GitHub Actions verification remain blocked on publication approval. Version 0.1.1 fixes multiline evidence handling after the pilot. Ruff passed and pytest with application coverage passed 22 tests with two opt-in skips, 88.66% statement coverage. No historical review was reclassified.

## Live verification update

Owner-approved public deployment to aks171105/ReviewBot. Main CI, read-only analysis and trusted publication ran on GitHub-hosted Linux. All eight initial review reports matched the PR head, recorded live Gemini output and had a corresponding COMMENT review from github-actions[bot]. Two inline comments, four human-review suggestions, one rejection and one clean PR. Repeating the trusted run on #1 preserved a single review and inline comment. See README for links. The final evaluation below records the subsequent label approvals. The clean refactor exposed a brittle integration test that mutated a literal threshold. The test now supplies a self-contained failing version.

## Final pilot evaluation

The developer approved the seven controlled judgments after AI-assisted review. All 11 suggestions from 20 live PR reviews now have approved labels. The [final report](docs/evaluation-results.md) separates the two versions and samples. The local combined export is reproducible with `python -m evaluation.evaluate --root reports/combined`. This completes the pilot. Automatic Gemini reviews and posting remain disabled after the trial.
