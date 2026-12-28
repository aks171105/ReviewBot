"""Create a blinded worksheet, validate approvals and compute observed rates."""

import argparse
import csv
import hashlib
import json
from collections import Counter
from pathlib import Path

from reviewbot.models import ReviewReport

LABELS = ("CORRECT", "INCORRECT", "HALLUCINATED", "INCONCLUSIVE")


def metrics(rows: list[dict], prs: int) -> dict:
    rated = [r for r in rows if r.get("label")]
    labels = Counter(r["label"] for r in rated)
    verified = [r for r in rated if r["classification"] == "VERIFIED"]
    definitive = [r for r in rated if r["label"] != "INCONCLUSIVE"]
    judged = [r for r in verified if r["label"] != "INCONCLUSIVE"]
    counts = Counter(r["classification"] for r in rows)
    results = {
        "unique_prs": prs,
        "generated": len(rows),
        "evaluated": len(rated),
        "average_per_pr": len(rows) / prs if prs else None,
        **{k: labels[k] for k in LABELS},
    }

    def rate(key, n, d):
        results[key] = {"numerator": n, "denominator": d, "percent": round(100 * n / d, 2) if d else None}

    rate("completion", len(rated), len(rows))
    rate("correct", labels["CORRECT"], len(rated))
    rate("rejected", labels["INCORRECT"] + labels["HALLUCINATED"], len(rated))
    rate("inconclusive", labels["INCONCLUSIVE"], len(rated))
    rate("verified_precision", sum(r["label"] == "CORRECT" for r in verified), len(verified))
    rate("raw_conclusive", labels["CORRECT"], len(definitive))
    rate("verified_conclusive", sum(r["label"] == "CORRECT" for r in judged), len(judged))
    rate("human_review", counts["NEEDS_HUMAN_REVIEW"], len(rows))
    rate("auto_rejected", counts["REJECTED"], len(rows))
    return results


def write(path: Path, fields: list, rows: list):
    with path.open("w", encoding="utf8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)


def evaluate(root: Path):
    root.mkdir(parents=True, exist_ok=True)
    worksheet = root / "annotations.csv"
    answers = {}
    if worksheet.exists():
        with worksheet.open(encoding="utf-8-sig", newline="") as stream:
            for row in csv.DictReader(stream):
                if row["id"] in answers:
                    raise ValueError("Duplicate judgment")
                answers[row["id"]] = row
    rows = []
    prs = {}
    tasks = []
    excluded = []
    for category in ("controlled", "external"):
        for path in sorted((root / category).glob("*/review.json")):
            data = path.read_bytes()
            report = ReviewReport.model_validate_json(data)
            if (
                report.status == "static_only"
                and not report.live_llm
                and report.provider == "none"
                and not report.suggestions
            ):
                excluded.append(
                    {
                        "category": category,
                        "url": report.pr_url,
                        "head": report.head_sha,
                        "status": report.status,
                        "files_reviewed": report.files_reviewed,
                        "limitations": json.dumps(report.limitations),
                    }
                )
                continue
            if not (
                report.live_llm
                and report.provider == "gemini"
                and report.status == "ok"
                and report.model_version
                and report.repository
                and report.pull_request
                and report.base_sha
                and report.head_sha
                and report.pr_url
                and report.review_date
                and report.analysis
                and (category == "controlled" or report.dry_run)
            ):
                raise ValueError(f"Require complete live PR report: {path}")
            key = report.repository.lower(), report.pull_request
            if key in prs:
                raise ValueError("Duplicate PR")
            meta = {
                "category": category,
                **report.model_dump(exclude={"suggestions", "limitations", "message", "analysis"}),
                "analysis": report.analysis.model_dump_json(),
            }
            prs[key] = meta
            for i, item in enumerate(report.suggestions):
                uid = hashlib.sha256(data).hexdigest() + f"-{i}"
                claim = item.suggestion.model_dump_json() if item.suggestion else json.dumps(item.reasons)
                task = {
                    "id": uid,
                    "url": report.pr_url,
                    "head": report.head_sha,
                    "claim": claim,
                    "label": "",
                    "explanation": "",
                    "reviewer": "",
                    "approved": "",
                }
                if uid in answers:
                    answer = answers.pop(uid)
                    for field in ("label", "explanation", "reviewer", "approved"):
                        task[field] = answer[field].strip()
                approved = task["approved"] == "YES"
                if approved and (
                    task["label"] not in LABELS or not task["explanation"] or not task["reviewer"]
                ):
                    raise ValueError("Incomplete approval")
                tasks.append(task)
                rows.append(
                    {
                        **meta,
                        **task,
                        "label": task["label"] if approved else "",
                        "classification": item.classification,
                        "reasons": json.dumps(item.reasons),
                    }
                )
    if answers:
        raise ValueError("Orphan annotation. Restore original report.")
    fields = ["id", "url", "head", "claim", "label", "explanation", "reviewer", "approved"]
    write(
        root / "prs.csv",
        list(next(iter(prs.values()), {"category": "", "repository": "", "pull_request": ""})),
        list(prs.values()),
    )
    write(root / "dataset.csv", list(rows[0]) if rows else fields + ["classification"], rows)
    if not worksheet.exists() or len(tasks) > 0:
        staging = root / "annotations.tmp"
        write(staging, fields, tasks)
        staging.replace(worksheet)
    results = {"all": metrics(rows, len(prs))}
    for cat in ("controlled", "external"):
        results[cat] = metrics(
            [r for r in rows if r["category"] == cat], sum(p["category"] == cat for p in prs.values())
        )
    (root / "metrics.json").write_text(json.dumps(results, indent=2), encoding="utf8")
    write(
        root / "excluded.csv",
        ["category", "url", "head", "status", "files_reviewed", "limitations"],
        excluded,
    )
    lines = [
        "# Human evaluation",
        "",
        f"Static-only runs excluded from metrics: {len(excluded)} (see excluded.csv).",
    ]
    for group, stats in results.items():
        lines.extend(["", f"## {group}", ""])
        for name, value in stats.items():
            if isinstance(value, dict):
                pct = value["percent"]
                value = f"{value['numerator']}/{value['denominator']} — " + (
                    "NOT YET MEASURED" if pct is None else f"{pct}%"
                )
            lines.append(f"- {name} = {value if value is not None else 'NOT YET MEASURED'}")
    (root / "report.md").write_text("\n".join(lines), encoding="utf8")
    return results


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--root", type=Path, default=Path("evaluation/data"))
    evaluate(parser.parse_args().root)
