from __future__ import annotations

import pytest

from pubquizzer.core.errors import ValidationError
from pubquizzer.core.media import MediaRef


def test_valid_media_ref_is_stored_normalized():
    ref = MediaRef(kind="image", path="assets\\Bild.png")
    assert ref.path == "assets/Bild.png"


@pytest.mark.parametrize(
    ("kind", "extension"),
    [("image", "png"), ("audio", "mp3"), ("video", "mp4")],
)
def test_every_media_kind_is_supported(kind, extension):
    ref = MediaRef(kind=kind, path=f"assets/file.{extension}")
    assert ref.kind == kind


@pytest.mark.parametrize(
    "path",
    [
        "/etc/passwd",
        "C:/windows/file.png",
        "../outside.png",
        "assets/../../outside.png",
        "",
    ],
)
def test_unsafe_or_empty_paths_are_rejected(path):
    with pytest.raises(ValidationError):
        MediaRef(kind="image", path=path)


def test_wrong_extension_is_rejected():
    with pytest.raises(ValidationError):
        MediaRef(kind="image", path="assets/sound.mp3")


def test_unknown_kind_is_rejected():
    with pytest.raises(ValidationError):
        MediaRef(kind="hologram", path="assets/x.png")


def test_serialisation_round_trip():
    ref = MediaRef(kind="audio", path="assets/fragu.ogg")
    assert MediaRef.from_dict(ref.to_dict()) == ref


def test_from_dict_requires_kind_and_path():
    with pytest.raises(ValidationError):
        MediaRef.from_dict({"path": "assets/x.png"})
    with pytest.raises(ValidationError):
        MediaRef.from_dict({"kind": "image"})
