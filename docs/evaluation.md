# Human evaluation protocol

## Exclusion and continuation rule

The initial 12 candidates include five with zero eligible source files. To fill the 12 external review slots, continue in the same descending order, replacing only static-only runs with zero reviewed files. Keep all original rows and record exclusions in excluded.csv. Every completed live review counts even with zero suggestions. Never extend the sample based on suggestion quality or quantity. Use python -m evaluation.remaining to process only missing reports in sequence. Failed attempts are stored separately and halt the batch. Keep raw reports and developer decisions unchanged when resuming.

Target 20 unique real GitHub PRs. Report each stratum separately. Keep the eight labeled controlled branches described in demo/README.md separate from 12 naturally occurring Requests PRs. The public repository license endpoint reported Apache-2.0. Check applicable permissions, terms and potentially sensitive content before any model call.

The external frame uses closed psf/requests PRs in descending creation order starting at #7671. Require an accessible public head repository and at least one eligible nonremoved Python patch. The initial public API reads established four candidate revisions in evaluation/external.csv before rate limiting. Resume with `python -m evaluation.sample`. The script looks at the newest 100 closed PRs, skips through the smallest frozen number and stops at 12 or exhaustion. Preserve the manifest. If the window moves, record missing slots and report the shortfall. Never choose PRs based on review output.

1. Confirm the free-tier project and authorized sharing. Use one configuration for the run. Run `python -m evaluation.review 7671` for each frozen candidate number. It uses dry-run and verifies the expected SHAs. Never post to these PRs. Archive errors outside evaluation/data and record exclusions, including quota limits. Leave unavailable tests marked not_run.
2. Put each original live controlled review.json from Actions under evaluation/data/controlled/PR_NUMBER/. External results use evaluation/data/external/PR_NUMBER/. Never modify raw reports. Keep zero-suggestion reviews. Use a single report per PR. A missing returned model version, mock run, incomplete status or duplicate blocks export.
3. Run `python -m evaluation.evaluate`. Inspect prs.csv for dates, model versions, prompt versions, revisions, test availability and diagnostics. The annotations.csv worksheet excludes automated classification. Keep a backup and edit only label, explanation, reviewer and approved. Use a text-safe CSV editor.
4. For each suggestion inspect the actual diff and surrounding code at the frozen head and compare the base. Cite lines, expected behavior, documentation or reproducible test results in the explanation. Reproduce safely with controlled tests when possible. Label CORRECT for a relevant genuine defect, INCORRECT for a wrong technical conclusion, HALLUCINATED for invented code, behavior or evidence, and INCONCLUSIVE for insufficient information. Use INCONCLUSIVE when a malformed item has no recoverable claim. Do not infer ground truth from automated status or another model. Ask a second reviewer about ambiguous cases, record disagreement and leave unresolved cases inconclusive.
5. The developer signs off by entering reviewer identity and YES under approved. Rerun evaluation. Review dataset.csv, metrics.json and report.md. IDs bind annotations to the original report bytes and suggestion index. Back up completed files.

Correct, rejected (incorrect plus hallucinated), and inconclusive each divide by all approved suggestions. Completion divides approvals by all generated suggestions. Verified precision divides approved correct verified items by all approved verified items. Compare raw_conclusive and verified_conclusive for precision without inconclusive labels. Human-review and automatic rejection rates use all generated suggestions. Average uses all unique reviewed PRs. Zero denominators yield null. Interpret partial results with their denominators. These labels measure correctness, not whether a maintainer merged a change.

## Initial external results

The frozen manifest contains 21 candidates. Nine had no eligible sources and 12 generated live Gemini reports under ReviewBot 0.1.0. Eight live reports had zero suggestions. Developer decisions after AI-assisted evidence review covered all four suggestions. This is a single-reviewer pilot, not blinded independent adjudication. Closed PRs can overlap in content. No external tests were executed.

|PR|Developer label|Evidence|
|---|---|---|
|7524|CORRECT|New None return conflicts with the annotated string overload.|
|7527|INCORRECT|Bare raise is valid. The diagnostic belongs to a different statement.|
|7532|INCONCLUSIVE|Real warning, but pre-existing and linked to the wrong diagnostic ID. Reviewer unsure of relevance.|
|7585|INCORRECT|Raising the original exception requires no explicit chain.|

Correct 1/4 (25%), rejected 2/4 (50%, both incorrect), inconclusive 1/4 (25%). All four were automatically rejected, so no verified precision can be estimated. Runtime errors were not established for #7524. Reproduce from local raw records with python -m evaluation.evaluate. The eight controlled PRs are linked in the README and use a newer validator. Do not mix new version results with this baseline.
