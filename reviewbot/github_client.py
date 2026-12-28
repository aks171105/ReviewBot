"""GitHub REST client with pagination, timeouts, and bounded retries."""

from __future__ import annotations

import time
from collections.abc import Callable
from dataclasses import dataclass
from typing import Any
from urllib.parse import quote

import requests

from reviewbot.diff_parser import FileDiff, file_diff_from_github
from reviewbot.errors import GitHubAPIError, GitHubAuthError, GitHubRateLimitError
from reviewbot.redaction import redact

Sleeper = Callable[[float], None]


@dataclass
class PullRequestRef:
    number: int
    title: str
    body: str
    base_sha: str
    head_sha: str
    base_ref: str
    head_ref: str
    base_repo_full_name: str
    head_repo_full_name: str
    private: bool
    html_url: str
    state: str
    draft: bool


class GitHubClient:
    """Small REST client. Tokens are sent as headers and never logged."""

    def __init__(
        self,
        token: str | None,
        *,
        base_url: str = "https://api.github.com",
        timeout: float = 30,
        session: requests.Session | None = None,
        sleeper: Sleeper = time.sleep,
        max_retries: int = 3,
    ) -> None:
        self.base_url = base_url.rstrip("/")
        self.timeout = timeout
        self.sleeper = sleeper
        self.max_retries = max_retries
        self.session = session or requests.Session()
        self.session.headers.update(
            {
                "Accept": "application/vnd.github+json",
                "X-GitHub-Api-Version": "2022-11-28",
                "User-Agent": "ReviewBot",
            }
        )
        if token:
            self.session.headers["Authorization"] = f"Bearer {token}"

    def get_pull_request(self, owner: str, repo: str, number: int) -> PullRequestRef:
        payload = self._json("GET", f"/repos/{owner}/{repo}/pulls/{number}")
        base = payload.get("base") or {}
        head = payload.get("head") or {}
        base_repo = base.get("repo") or {}
        head_repo = head.get("repo") or {}
        private = bool((base_repo or {}).get("private", True) or (head_repo or {}).get("private", True))
        return PullRequestRef(
            number=int(payload.get("number") or number),
            title=str(payload.get("title") or ""),
            body=str(payload.get("body") or ""),
            base_sha=str(base.get("sha") or ""),
            head_sha=str(head.get("sha") or ""),
            base_ref=str(base.get("ref") or ""),
            head_ref=str(head.get("ref") or ""),
            base_repo_full_name=str(base_repo.get("full_name") or f"{owner}/{repo}"),
            head_repo_full_name=str(head_repo.get("full_name") or ""),
            private=private,
            html_url=str(payload.get("html_url") or ""),
            state=str(payload.get("state") or ""),
            draft=bool(payload.get("draft")),
        )

    def get_changed_files(self, owner: str, repo: str, number: int) -> list[FileDiff]:
        files: list[FileDiff] = []
        for item in self._paginate(f"/repos/{owner}/{repo}/pulls/{number}/files"):
            files.append(file_diff_from_github(item))
        return files

    def get_file_text(self, owner: str, repo: str, path: str, ref: str) -> str | None:
        quoted = quote(path, safe="/")
        try:
            response = self._request(
                "GET",
                f"/repos/{owner}/{repo}/contents/{quoted}",
                params={"ref": ref},
                headers={"Accept": "application/vnd.github.raw"},
            )
        except GitHubAPIError as exc:
            if "404" in str(exc):
                return None
            raise
        return response.content.decode("utf-8", errors="replace")

    def list_review_comments(self, owner: str, repo: str, number: int) -> list[dict[str, Any]]:
        return list(self._paginate(f"/repos/{owner}/{repo}/pulls/{number}/comments"))

    def list_issue_comments(self, owner: str, repo: str, number: int) -> list[dict[str, Any]]:
        return list(self._paginate(f"/repos/{owner}/{repo}/issues/{number}/comments"))

    def list_reviews(self, owner: str, repo: str, number: int) -> list[dict[str, Any]]:
        return list(self._paginate(f"/repos/{owner}/{repo}/pulls/{number}/reviews"))

    def pulls_for_commit(self, owner: str, repo: str, sha: str) -> list[int]:
        """Return pull request numbers associated with a commit SHA."""
        if not _is_sha(sha):
            raise GitHubAPIError("commit SHA must be hexadecimal")
        response = self._request("GET", f"/repos/{owner}/{repo}/commits/{sha}/pulls")
        payload = response.json()
        if not isinstance(payload, list):
            raise GitHubAPIError("GitHub returned an unexpected commit-pulls payload")
        numbers: list[int] = []
        for item in payload:
            if isinstance(item, dict) and item.get("number") is not None:
                numbers.append(int(item["number"]))
        return numbers

    def create_review(
        self,
        owner: str,
        repo: str,
        number: int,
        *,
        commit_id: str,
        body: str,
        comments: list[dict[str, Any]],
    ) -> dict[str, Any]:
        payload: dict[str, Any] = {
            "commit_id": commit_id,
            "event": "COMMENT",
            "body": body,
        }
        if comments:
            payload["comments"] = comments
        return self._json("POST", f"/repos/{owner}/{repo}/pulls/{number}/reviews", json_body=payload)

    def _paginate(self, path: str) -> list[dict[str, Any]]:
        url: str | None = self._url(path)
        params: dict[str, Any] | None = {"per_page": 100}
        items: list[dict[str, Any]] = []
        while url:
            response = self._request("GET", url, params=params)
            payload = response.json()
            if isinstance(payload, dict):
                batch = payload.get("items") or []
            else:
                batch = payload
            items.extend(batch)
            url = _next_link(response)
            params = None
        return items

    def _json(self, method: str, path: str, json_body: dict[str, Any] | None = None) -> dict[str, Any]:
        response = self._request(method, path, json_body=json_body)
        data = response.json()
        if not isinstance(data, dict):
            raise GitHubAPIError("GitHub returned a response that was not an object")
        return data

    def _request(
        self,
        method: str,
        path_or_url: str,
        *,
        params: dict[str, Any] | None = None,
        json_body: dict[str, Any] | None = None,
        headers: dict[str, str] | None = None,
    ) -> requests.Response:
        url = path_or_url if path_or_url.startswith("http") else self._url(path_or_url)
        last_error: Exception | None = None
        if not url.startswith(self.base_url + "/"):
            raise GitHubAPIError("unexpected pagination origin")
        for attempt in range(self.max_retries if method == "GET" else 1):
            try:
                response = self.session.request(
                    method,
                    url,
                    params=params,
                    json=json_body,
                    headers=headers,
                    timeout=self.timeout,
                )
            except requests.Timeout as exc:
                last_error = exc
                self._backoff(attempt)
                continue
            except requests.RequestException as exc:
                last_error = exc
                self._backoff(attempt)
                continue
            if response.status_code == 401 or _bad_credentials(response):
                raise GitHubAuthError("GitHub authentication failed")
            if response.status_code == 429 or (response.status_code == 403 and _is_rate_limit(response)):
                if attempt + 1 >= self.max_retries:
                    raise GitHubRateLimitError("GitHub rate limit reached")
                self._backoff(attempt, response)
                continue
            if response.status_code >= 500:
                last_error = GitHubAPIError(f"GitHub server error {response.status_code}")
                self._backoff(attempt, response)
                continue
            if response.status_code >= 400:
                detail = redact(response.text[:300])
                raise GitHubAPIError(f"GitHub request failed with {response.status_code}: {detail}")
            return response
        raise GitHubAPIError(f"GitHub request failed after retries: {redact(str(last_error or 'unknown'))}")

    def _backoff(self, attempt: int, response: requests.Response | None = None) -> None:
        delay = 1.0 * (attempt + 1)
        if response is not None:
            retry_after = response.headers.get("Retry-After")
            if retry_after and retry_after.isdigit():
                delay = min(float(retry_after), 30.0)
        self.sleeper(delay)

    def _url(self, path: str) -> str:
        if path.startswith("http"):
            return path
        return f"{self.base_url}{path}"


def _next_link(response: requests.Response) -> str | None:
    header = response.headers.get("Link") or ""
    for part in header.split(","):
        if 'rel="next"' in part:
            return part.split(";")[0].strip().strip("<>")
    return None


def _is_rate_limit(response: requests.Response) -> bool:
    remaining = response.headers.get("X-RateLimit-Remaining")
    if remaining == "0":
        return True
    text = response.text.lower()
    return "rate limit" in text or "secondary rate" in text


def _bad_credentials(response: requests.Response) -> bool:
    if response.status_code != 403:
        return False
    return "bad credentials" in response.text.lower()


def _is_sha(value: str) -> bool:
    return (
        bool(value)
        and all(character in "0123456789abcdefABCDEF" for character in value)
        and 7 <= len(value) <= 40
    )
