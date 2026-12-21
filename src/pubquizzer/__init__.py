"""Pubquizzer - create, present and score pub quizzes.

The package is split into:

* :mod:`pubquizzer.core` - pure logic, no UI, no I/O side effects (heavily unit tested).
* :mod:`pubquizzer.ui` - Qt views (added from step 3 onwards).
"""

from __future__ import annotations

__version__ = "0.1.0"
APP_NAME = "Pubquizzer"

__all__ = ["__version__", "APP_NAME"]
