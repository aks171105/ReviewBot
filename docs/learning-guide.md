# Learning ReviewBot

Run python -m reviewbot.demo and open reports/mock.json. Find the unused import. Follow it through pipeline.scan, static_analysis and the pytest results. Then compare the three mock suggestions in validation.classify. One has exact evidence, another lacks confidence and the last cites line 999. No key is needed.

Try changing the age boundary in a disposable copy. At 65 the expected discount stays 10. The altered expression produces zero, so pytest reports an assertion failure. The test gives a reviewer a concrete counterexample. Automated inline comments stop until the tests pass.

For a real PR, main reads configuration and github_client downloads data. diff_parser tracks lines, paths keeps writes inside a temporary directory and pipeline combines the evidence. controlled and pytest_runner execute the approved example. analysis_io checks the report. prompt prepares input, providers invokes Gemini or a mock and models checks the response shape. validation decides the queue, fingerprint identifies repeats and publish builds a COMMENT review. evaluation.evaluate counts developer decisions. See architecture.md for helper modules.

## Interview questions and answers

1. **What is a pull request?** A request to review changes between branches before merging.
2. **What is a GitHub Action?** A reusable automation step. action.yml groups shell steps into a composite action.
3. **How is a workflow different?** A workflow chooses events, permissions, runners and jobs that use actions.
4. **What is a head SHA?** The commit identifier for the proposed change. Publishing checks that it is still current.
5. **Why retain a base SHA?** It identifies the comparison revision and binds reports to the same baseline.
6. **How does a unified diff work?** Each hunk gives old and new starting lines and lengths. Plus lines advance the new counter and minus lines advance the old.
7. **What does context do?** An unchanged line advances both counters and helps locate the edit.
8. **What is RIGHT in a GitHub comment?** It selects the new version of the file. ReviewBot only promotes added lines.
9. **How are deleted files handled?** There is no new line to attach to, so the source scanner skips them.
10. **What happens to incomplete patches?** A source-backed claim can enter the human queue but cannot pass the reliable-line gate.
11. **What is an LLM API?** A remote service that accepts a prompt and returns generated content through a client such as google-genai.
12. **Why use Pydantic?** It checks types, length bounds, categories and confidence before using model output.
13. **What is a hallucination?** An invented fact such as a failure ID that never appeared in the results.
14. **Why validate a fluent explanation?** Fluent language cannot establish that the claimed line exists or demonstrates the defect.
15. **What does static analysis mean?** Inspecting code without running the application. Ruff F401 flags an unused import.
16. **What does Bandit add?** Security-oriented Python diagnostics with test IDs, severity and confidence.
17. **What is an AST?** A structured representation of syntax. A function node exposes default arguments and its line range.
18. **Why compare the baseline?** A pre-existing warning should not automatically become a new PR defect.
19. **What can the comparison miss?** Two identical diagnostics in the same file can share the comparison key.
20. **What does pytest do?** It discovers tests, executes them and reports failed assertions, skips and errors.
21. **Why JUnit XML?** A machine-readable report separates counts and failure details from terminal output.
22. **Why use defusedxml?** It blocks unsafe XML features such as the DTDs forbidden by this runner.
23. **What is a regression?** Previously working behavior breaks. The boundary fixture demonstrates a failure at age 65.
24. **Can a green suite prove correctness?** No. The controlled tests never call the example resource reader.
25. **What happens if tests time out?** The report records timeout and automatic inline verification is disabled.
26. **Why separate jobs?** PR tests can run arbitrary Python. The trusted review job owns the key and write permission and only reads their results as data.
27. **Why recompute diagnostics?** A PR could forge uploaded analyzer output. The trusted job fetches the sources independently.
28. **Why restrict forks?** The initial deployment permits privileged review only for trusted same-repository development.
29. **How is prompt injection reduced?** Source is delimited as data, instructions inside it are disallowed, automatic tools are disabled and outputs face independent checks.
30. **Can a model choose a shell command?** No. The runner controls the subprocess argument arrays.
31. **What does the score mean?** A heuristic tally for evidence and confidence. It has no statistical calibration.
32. **Can high model confidence override missing evidence?** No. Model confidence supplies at most ten points and independent gates still apply.
33. **When does a suggestion get rejected?** An invalid schema, duplicate, invented reference or impossible line triggers rejection.
34. **When does a suggestion need human review?** A grounded concern without an exact matching diagnostic or passing tests requires manual checking.
35. **How are reruns handled?** A per-commit review marker skips repeated submissions and fingerprints identify individual comments.
36. **Why avoid retrying a POST?** A timeout can occur after GitHub has already accepted the submission.
37. **Does dry-run disable Gemini?** No. Use --static-only to prevent generation or run the offline mock demo.
38. **What happens on Gemini quota exhaustion?** The run records quota_exhausted without switching to another model.
39. **Why is the annotation sheet separate?** Reviewers can judge the claim without seeing the automated classification in the sheet.
40. **How is correct percentage calculated?** Divide approved CORRECT labels by all approved labels and multiply by 100.
41. **How is rejection percentage calculated?** Divide approved INCORRECT plus HALLUCINATED labels by all approved labels and multiply by 100.
42. **What does zero denominator mean?** There is no measured rate. JSON stores null and Markdown reports NOT YET MEASURED.
43. **Why include zero-suggestion PRs?** They affect the mean number of suggestions per reviewed PR.
44. **What is verified precision?** The fraction of approved verified suggestions judged correct. The conclusive variant omits inconclusive judgments.
45. **Why separate controlled and external results?** Seeded examples and naturally occurring changes have different sampling biases.
