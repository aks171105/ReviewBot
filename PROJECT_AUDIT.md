# ReviewBot takeover audit

Baseline before takeover edits, Windows, Python 3.12.0 in .venv. Git is installed but git status reports no repository. gh 2.108.0 has no active login. No Markdown, development status, tests, manifests, Actions, evaluation or demo files were present. A recursive filename check found no .env and GEMINI_API_KEY was absent from the process. No credentials were read. The initial public API probe for psf/requests #6000 returned HTTP 404. This establishes connectivity only.

## Existing application inventory

* __init__, config, errors and models define versions, settings, exceptions and typed data. Settings repeats low_model_confidence. Evidence and remediation can be empty. The free model catalog cannot establish billing status.
* github_client implements PR metadata, contents, pagination and COMMENT reviews. Retries cover POST and can duplicate submissions. Link targets can cross origins with credentials. Missing visibility fields default to public.
* diff_parser and paths parse hunks and constrain relative paths. Header-like additions can reset a hunk. Omitted patches are handled but partial hunks need checks. Windows drive and device paths need restrictions.
* static_analysis contains Ruff and Bandit subprocesses, AST checks, context and baseline comparison. Tool configuration and source roots need isolation. A finding on the same line alone cannot establish a model claim.
* pytest_runner parses JUnit and runs fixed commands. It inherits credentials and can classify missing XML as passing. analysis_io checks size after reading and accepts producer trust flags. PR tests can forge their outputs.
* prompt, llm and providers support fenced input, Gemini and explicit mocks. Long diffs can displace evidence. logging_config and redaction offer partial filtering. fingerprint hashes titles that can change across runs.
* Missing orchestration, validation, publication gates, workflows, dataset and annotation review prevent either acceptance requirement from being demonstrated.

## Checks

python -m pytest -q collected zero tests. ruff check reviewbot reported PIE794, PIE810 twice, FURB188, UP035, ISC004 and F841. No baseline coverage or accuracy is available. This is a source and local environment audit, with no remote write or live generation.
