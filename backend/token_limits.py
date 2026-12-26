"""Shared validation errors for model token limits."""


class QuestionTooLongError(ValueError):
    """Raised when a question exceeds a model's input budget (no silent truncation)."""
