# Limitations

* Only Python source is analyzed. Large, binary, generated, sensitive and inaccessible files can be excluded. Prompt truncation, unusual filenames, pure renames and missing patches reduce coverage.
* An exact diagnostic confirms what an analyzer said. A tool can be wrong. Severity is model-reported. The conservative wording requirement can miss real defects and may produce no verified comments. Passing tests cover only exercised paths. A candidate failure blocks all inline findings while a human investigates.
* Automated test execution is scoped to the controlled pricing app. Other projects need an approved test harness. External tests are unavailable by default. Artifacts and prompt fences do not prove honesty. Hallucinations can reach the human queue.
* A repeated diagnostic in a different function may match the base. Only the selected files are compared. Ruff and Bandit output is capped per tool. Subprocess output, API responses and artifact downloads can consume resources before post-processing limits.
* Fork workflows skip privileged review. GitHub may omit a workflow_run PR association. Rechecking SHAs reduces races but GitHub does not provide an atomic compare-and-post operation. A forged marker could suppress a review.
* API quotas and free offerings change. Model identifiers can be aliases. Save the returned model version. The controlled trial used standard Linux runners and Gemini. Availability can change.
* Eight seeded examples and a small single-project external sample cannot estimate general quality. A single annotator introduces judgment bias. Report inconclusive and unannotated cases and avoid marketing claims.
