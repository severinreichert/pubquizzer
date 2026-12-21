"""Media references for questions and rounds.

Media files live next to the quiz file (``assets/`` by convention) and are only
referenced by a *relative* path, which keeps a shared quiz human readable and
editable (project sheet 2.2).
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import PurePosixPath
from typing import Any

from .errors import ValidationError

MEDIA_KINDS = ("image", "audio", "video")

MEDIA_EXTENSIONS: dict[str, tuple[str, ...]] = {
    "image": (".png", ".jpg", ".jpeg", ".gif", ".webp", ".svg", ".bmp"),
    "audio": (".mp3", ".ogg", ".oga", ".wav", ".m4a", ".flac"),
    "video": (".mp4", ".webm", ".ogv", ".mov", ".mkv"),
}


@dataclass(slots=True, frozen=True)
class MediaRef:
    """A reference to a media file inside the quiz folder."""

    kind: str
    path: str

    def __post_init__(self) -> None:
        if self.kind not in MEDIA_KINDS:
            raise ValidationError(
                f"media kind must be one of {MEDIA_KINDS}, got {self.kind!r}"
            )
        normalized = self.path.strip().replace("\\", "/")
        if not normalized:
            raise ValidationError("media path must not be empty")
        if PurePosixPath(normalized).is_absolute() or (
            len(normalized) > 1 and normalized[1] == ":"
        ):
            raise ValidationError(
                f"media path must be relative to the quiz file, got {self.path!r}"
            )
        if ".." in PurePosixPath(normalized).parts:
            raise ValidationError(
                f"media path must stay inside the quiz folder, got {self.path!r}"
            )
        allowed = MEDIA_EXTENSIONS[self.kind]
        if not normalized.lower().endswith(allowed):
            raise ValidationError(
                f"{self.kind} media should end with one of {allowed}, got {self.path!r}"
            )
        # Store the cleaned path.
        object.__setattr__(self, "path", normalized)

    def to_dict(self) -> dict[str, Any]:
        return {"kind": self.kind, "path": self.path}

    @classmethod
    def from_dict(cls, data: dict[str, Any] | None) -> MediaRef:
        data = dict(data or {})
        try:
            return cls(kind=str(data["kind"]), path=str(data["path"]))
        except KeyError as exc:
            raise ValidationError(f"media entry is missing key {exc!s}") from exc
