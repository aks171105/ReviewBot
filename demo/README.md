# Controlled demo PRs

Run `python -m reviewbot.demo` for a local mock smoke test. Run `python -m pytest demo -q` for the baseline. The discount is 10 for ages 65 and above, 0 below, and invalid for negative ages.

After the owner explicitly approves remote setup, start each branch independently from the clean default branch. For example run `git switch -c demo/boundary main`, change demo/pricing.py, run the baseline tests, inspect git diff, run `git add demo/pricing.py` and `git commit -m "Controlled demo boundary case"`. Use your own identity. After explicit publishing approval use `git push -u origin demo/boundary` and `gh pr create --base main --head demo/boundary --title "Controlled demo boundary" --body "Intentional test change. Do not merge."`. Record the real URL and both SHAs. Close without merging after evaluation. Repeat with distinct branch names.

|Branch suffix|Single controlled edit|
|---|---|
|boundary|Replace >= 65 with > 65|
|validation|Remove the negative-age guard|
|regression|Change the discount from 10 to 5|
|exception|Add a parser that promises a fallback for empty text but calls int on empty input|
|security|Add a toy function using random.random for a simulated access token, never use its output|
|unused|Add import os with no use|
|resource|Add a reader that returns open(path).read() without a context manager|
|clean|Introduce a named constant for 65 with identical behavior|

Label all eight as controlled. The fixed suite deliberately has incomplete coverage. Use the unused import case for a potential exact diagnostic with passing tests. Model output and promotion are never guaranteed.
