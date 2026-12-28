# ReviewBot pilot report

Reviews ran on 28 December 2026 using Gemini `gemini-3.5-flash-lite` and prompt version 1.1.0.

## Evaluation results

In a pilot across **20 GitHub pull requests**, Gemini generated **11 suggestions**. The developer reviewed the evidence with AI assistance and approved all 11 labels. Of those suggestions, **7 were correct (63.64%)**, **2 were incorrect (18.18%)** and **2 were inconclusive (18.18%)**. None were labeled hallucinated.

|Sample|PRs|Suggestions|Correct|Incorrect or hallucinated|Inconclusive|
|---|---:|---:|---:|---:|---:|
|Public Requests PRs (v0.1.0)|12|4|1|2|1|
|Controlled demos (v0.1.1)|8|7|6|0|1|
|**Combined**|20|11|7|2|2|

Both inline comments were judged correct. The validator also rejected two correct suggestions. With only two posted comments and different versions across samples, this pilot cannot establish general accuracy. Acceptance here means the developer judged a finding correct, regardless of whether anyone applied the suggested fix.

## What the numbers measure

One developer approved all 11 judgments after reviewing AI-assisted explanations of the code, tests and diagnostics. This was a single-reviewer assessment. The reviewer could see the automated results. Each percentage uses all 11 suggestions, including inconclusive judgments. Rejected suggestions in the human assessment comprise 2 incorrect and 0 hallucinated claims.

The external sample included 12 live reviews of public psf/requests PRs. Nine additional candidates with no eligible source were logged separately and excluded before generation. External reviews used dry-run mode without executing repository tests. The eight controlled PRs included seven seeded changes and one clean refactor. They used the baseline pytest suite on both revisions. The first completed review per PR was counted once, including PRs with no suggestions.

Nine of the 20 reviewed PRs produced no suggestions. The average was 0.55 suggestions per PR. A zero-suggestion review does not establish the absence of defects.

## Automated decisions compared with developer judgments

|Automated decision|Total|Correct|Incorrect|Hallucinated|Inconclusive|
|---|---:|---:|---:|---:|---:|
|VERIFIED|2|2|0|0|0|
|NEEDS_HUMAN_REVIEW|4|3|0|0|1|
|REJECTED|5|2|2|0|1|

ReviewBot queued 4/11 suggestions (36.36%) for human review and automatically rejected 5/11 (45.45%). The two verified comments both came from controlled examples. Among conclusive judgments, 7/9 raw suggestions (77.78%) and 2/2 verified suggestions (100%) were correct. The sample is too small to infer an improvement in precision.

Two correct findings were automatically rejected. Requests #7524 identified a return-type mismatch using multiline evidence that the earlier validator rejected. Demo #5 identified an empty-input error but cited the docstring one line above the implementation. Demo #6 was inconclusive because the weak random-number generator was explicitly used for simulation.

## Review ledger

Each row links to the PR and the original reviewed revision. A dash indicates no suggestion.

|PR|Reviewed head|Automated decision|Developer label|
|---|---|---|---|
|[aks171105/ReviewBot #1](https://github.com/aks171105/ReviewBot/pull/1)|[baf4d463e6](https://github.com/aks171105/ReviewBot/commit/baf4d463e62d0ee87734d76ed345864146cc2432)|VERIFIED|CORRECT|
|[aks171105/ReviewBot #2](https://github.com/aks171105/ReviewBot/pull/2)|[470a436348](https://github.com/aks171105/ReviewBot/commit/470a4363485de4340ad3d821e7acadae158cc686)|NEEDS_HUMAN_REVIEW|CORRECT|
|[aks171105/ReviewBot #3](https://github.com/aks171105/ReviewBot/pull/3)|[3c870f0c25](https://github.com/aks171105/ReviewBot/commit/3c870f0c254eaf3e98ab5d8fbd2fbb80d62cab4e)|NEEDS_HUMAN_REVIEW|CORRECT|
|[aks171105/ReviewBot #4](https://github.com/aks171105/ReviewBot/pull/4)|[04a30f8e88](https://github.com/aks171105/ReviewBot/commit/04a30f8e88920e5e5963bba30430431413c47257)|NEEDS_HUMAN_REVIEW|CORRECT|
|[aks171105/ReviewBot #5](https://github.com/aks171105/ReviewBot/pull/5)|[14d88f8979](https://github.com/aks171105/ReviewBot/commit/14d88f897954524b84565caedc1b5ca30acf1598)|REJECTED|CORRECT|
|[aks171105/ReviewBot #6](https://github.com/aks171105/ReviewBot/pull/6)|[6bb7dd5abf](https://github.com/aks171105/ReviewBot/commit/6bb7dd5abfe4aa2bb1d4c3593420dde434acead3)|NEEDS_HUMAN_REVIEW|INCONCLUSIVE|
|[aks171105/ReviewBot #7](https://github.com/aks171105/ReviewBot/pull/7)|[640dfea27c](https://github.com/aks171105/ReviewBot/commit/640dfea27c7dd998ca86da717f52dbec921b1cfb)|VERIFIED|CORRECT|
|[aks171105/ReviewBot #8](https://github.com/aks171105/ReviewBot/pull/8)|[a226693748](https://github.com/aks171105/ReviewBot/commit/a2266937489dd1a9438b074cc12d310d9fcca414)|-|-|
|[psf/requests #7524](https://github.com/psf/requests/pull/7524)|[5f63c02876](https://github.com/psf/requests/commit/5f63c02876fce0caf045c2b19abb57cd2447cec7)|REJECTED|CORRECT|
|[psf/requests #7527](https://github.com/psf/requests/pull/7527)|[721c25cacb](https://github.com/psf/requests/commit/721c25cacb1e4bb6ae7bb5bd01eb67f48ae47d7c)|REJECTED|INCORRECT|
|[psf/requests #7532](https://github.com/psf/requests/pull/7532)|[178930dac3](https://github.com/psf/requests/commit/178930dac39ce71b1d7fccfd1114da8441333f74)|REJECTED|INCONCLUSIVE|
|[psf/requests #7541](https://github.com/psf/requests/pull/7541)|[4a0f7768f7](https://github.com/psf/requests/commit/4a0f7768f7516fe32ce309e251185ab594c0a8df)|-|-|
|[psf/requests #7552](https://github.com/psf/requests/pull/7552)|[4250e6b32b](https://github.com/psf/requests/commit/4250e6b32b48e94860a3a0dc19c168ecc90086c6)|-|-|
|[psf/requests #7570](https://github.com/psf/requests/pull/7570)|[44d3d91f27](https://github.com/psf/requests/commit/44d3d91f270fd83622a8b4d339722f183606d41b)|-|-|
|[psf/requests #7572](https://github.com/psf/requests/pull/7572)|[eb326c853a](https://github.com/psf/requests/commit/eb326c853afdd180b7852e4651e728f8dc1266dc)|-|-|
|[psf/requests #7575](https://github.com/psf/requests/pull/7575)|[761367de52](https://github.com/psf/requests/commit/761367de5251183f84049252884849e18906dfd8)|-|-|
|[psf/requests #7577](https://github.com/psf/requests/pull/7577)|[071d4c31d4](https://github.com/psf/requests/commit/071d4c31d49a20906912f0aa9873b674accacf4b)|-|-|
|[psf/requests #7585](https://github.com/psf/requests/pull/7585)|[30d87aa463](https://github.com/psf/requests/commit/30d87aa46352a8919f346598ab1e48652f17a24a)|REJECTED|INCORRECT|
|[psf/requests #7586](https://github.com/psf/requests/pull/7586)|[9820a0c297](https://github.com/psf/requests/commit/9820a0c297d4c3e3f7359b617b5082f24c63c79e)|-|-|
|[psf/requests #7671](https://github.com/psf/requests/pull/7671)|[3aa6f321c0](https://github.com/psf/requests/commit/3aa6f321c0c7d8639aa02b14d3f2707cd31716a1)|-|-|

## Reproduction and limits

The [evaluation protocol](evaluation.md) describes sampling and labels. The [demo table](../README.md#live-github-actions-demo) links the original trusted runs. Run `python -m evaluation.evaluate --root reports/combined` in the original workspace with its saved JSON inputs and approved annotations to regenerate metrics. The public repository contains aggregate results and PR references. The raw reports and reviewer worksheets remain local.

The controlled sample supplied 7 of 11 suggestions, including 6 of 7 correct findings. The external sample came from one project and used an earlier validator. Treat the combined rate as a description of these observations. It cannot estimate recall, maintainer acceptance, or performance on an arbitrary new repository.
