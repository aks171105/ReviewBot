"""Pydantic schemas shared by the CLI, validators, and reports."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

Category = Literal[
    "logical_error",
    "boundary_condition",
    "unhandled_exception",
    "security",
    "resource_management",
    "incorrect_api_usage",
    "performance",
    "maintainability",
    "missing_validation",
    "regression",
]
Severity = Literal["critical", "high", "medium", "low", "info"]
Classification = Literal["VERIFIED", "NEEDS_HUMAN_REVIEW", "REJECTED"]
HumanLabel = Literal["CORRECT", "INCORRECT", "HALLUCINATED", "INCONCLUSIVE"]
ToolStatus = Literal["success", "failed", "not_run"]
PytestStatus = Literal[
    "passed",
    "failed",
    "no_tests_collected",
    "dependency_failure",
    "timeout",
    "infrastructure_failure",
    "not_run",
]


class Suggestion(BaseModel):
    """One structured suggestion returned by the language model."""

    model_config = ConfigDict(extra="forbid", strict=True, str_strip_whitespace=True)

    suggestion_id: str = Field(min_length=1, max_length=64)
    file_path: str = Field(min_length=1, max_length=400)
    line_number: int = Field(ge=1)
    category: Category
    severity: Severity
    title: str = Field(min_length=4, max_length=160)
    explanation: str = Field(min_length=20, max_length=4000)
    code_evidence: str = Field(min_length=1, max_length=2000)
    remediation: str = Field(min_length=1, max_length=2000)
    model_confidence: float = Field(ge=0.0, le=1.0)
    referenced_static_findings: list[str] = Field(default_factory=list, max_length=10)
    referenced_test_failures: list[str] = Field(default_factory=list, max_length=10)


class ReviewLLMOutput(BaseModel):
    """Top-level JSON object requested from the model."""

    model_config = ConfigDict(extra="forbid", strict=True, str_strip_whitespace=True)

    suggestions: list[Suggestion] = Field(default_factory=list)


class StaticFinding(BaseModel):
    """A normalized diagnostic from Ruff, Bandit, or the AST checks."""

    model_config = ConfigDict(extra="ignore")

    finding_id: str
    tool: Literal["ruff", "bandit", "ast"]
    code: str
    file_path: str
    line_number: int
    message: str
    severity: str = "unknown"
    confidence: str = "unknown"
    remediation: str | None = None
    introduced: bool | None = None


class ToolRun(BaseModel):
    """Outcome of one analyzer. A failure is never treated as a clean scan."""

    model_config = ConfigDict(extra="ignore")

    tool: str
    status: ToolStatus
    exit_code: int | None = None
    findings: list[StaticFinding] = Field(default_factory=list)
    error_message: str | None = None

    @property
    def clean(self) -> bool:
        return self.status == "success" and not self.findings


class TestFailure(BaseModel):
    model_config = ConfigDict(extra="ignore")

    node_id: str
    file_path: str | None = None
    message: str = ""
    traceback: str = ""


class PytestReport(BaseModel):
    model_config = ConfigDict(extra="ignore")

    status: PytestStatus
    exit_code: int | None = None
    collected: int = 0
    passed: int = 0
    failed: int = 0
    skipped: int = 0
    duration_seconds: float = 0.0
    failures: list[TestFailure] = Field(default_factory=list)
    error_message: str | None = None
    source: Literal["local", "analysis_artifact", "unavailable"] = "local"


class AnalysisArtifact(BaseModel):
    """Bounded analysis data. Callers must treat this as data, never as code to run."""

    model_config = ConfigDict(extra="ignore")

    reviewbot_artifact_version: Literal["1"] = "1"
    ruff: ToolRun
    bandit: ToolRun
    ast_analysis: ToolRun
    pytest: PytestReport
    limitations: list[str] = Field(default_factory=list)
    base_sha: str = ""
    head_sha: str = ""
    tested_digest: str = ""
    base_tests: PytestReport | None = None
    baseline_compared: bool = False
    trusted_tests: bool = False


class EvidenceScore(BaseModel):
    score: int
    valid_code_reference: bool = False
    static_match: bool = False
    ast_match: bool = False
    trusted_test_match: bool = False
    untrusted_test_reference: bool = False
    context_complete: bool = False
    model_confidence_points: int = 0
    contradicted: bool = False
    notes: list[str] = Field(default_factory=list)


class ValidatedSuggestion(BaseModel):
    suggestion: Suggestion | None = None
    classification: Classification
    reasons: list[str]
    score: EvidenceScore
    publish_inline: bool = False
    fingerprint: str | None = None
    raw_invalid: str | None = None


class ReviewReport(BaseModel):
    """Machine-readable result of one review run."""

    model_config = ConfigDict(extra="ignore")

    review_date: str = ""
    model_version: str = ""
    pr_url: str = ""
    reviewbot_version: str
    prompt_version: str
    provider: str
    model: str | None = None
    live_llm: bool = False
    status: str
    repository: str | None = None
    pull_request: int | None = None
    base_sha: str | None = None
    head_sha: str | None = None
    dry_run: bool = True
    files_reviewed: int = 0
    suggestions: list[ValidatedSuggestion] = Field(default_factory=list)
    analysis: AnalysisArtifact | None = None
    limitations: list[str] = Field(default_factory=list)
    message: str = ""

    def counts(self) -> dict[str, int]:
        verified = human = rejected = 0
        for item in self.suggestions:
            if item.classification == "VERIFIED":
                verified += 1
            elif item.classification == "NEEDS_HUMAN_REVIEW":
                human += 1
            else:
                rejected += 1
        return {
            "total": len(self.suggestions),
            "verified": verified,
            "needs_human_review": human,
            "rejected": rejected,
            "inline": sum(1 for item in self.suggestions if item.publish_inline),
        }
