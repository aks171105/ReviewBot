"""Exceptions raised by ReviewBot."""


class ReviewBotError(Exception):
    """Base error for expected ReviewBot failures."""


class ConfigurationError(ReviewBotError):
    """The user-supplied configuration cannot be used safely."""


class GitHubAuthError(ReviewBotError):
    """GitHub rejected the supplied token."""


class GitHubRateLimitError(ReviewBotError):
    """GitHub rate limit was exhausted."""


class GitHubAPIError(ReviewBotError):
    """GitHub returned an error or the request failed."""


class QuotaExhaustedError(ReviewBotError):
    """The free Gemini quota is exhausted. ReviewBot does not switch to a paid model."""


class LLMResponseError(ReviewBotError):
    """The model response was empty, truncated, or not usable JSON."""


class StalePullRequestError(ReviewBotError):
    """The pull request head changed before comments could be published."""
