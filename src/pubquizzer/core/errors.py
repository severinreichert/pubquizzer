"""Custom exceptions used across the core package."""

from __future__ import annotations


class PubquizzerError(Exception):
    """Base class for all Pubquizzer errors."""


class ValidationError(PubquizzerError):
    """Raised when data does not satisfy the domain rules (e.g. duplicate ids)."""


class UnknownQuestionType(ValidationError):
    """Raised when a quiz references a question type that is not registered."""


class SchemaError(PubquizzerError):
    """Raised when a file cannot be read because its format is unknown/outdated."""
