"""Tests for the Attachment dataclass in obsidian_mcp.models.attachment."""

from pathlib import Path

from obsidian_mcp.models.attachment import Attachment


def _make_attachment(**kwargs) -> Attachment:
    defaults = dict(
        path=Path("/vault/attachments/photo.png"),
        relative_path="photo.png",
        name="photo.png",
        suffix=".png",
        size=1024,
    )
    defaults.update(kwargs)
    return Attachment(**defaults)


def test_attachment_path():
    a = _make_attachment(path=Path("/vault/attachments/photo.png"))
    assert a.path == Path("/vault/attachments/photo.png")


def test_attachment_relative_path():
    a = _make_attachment(relative_path="screenshots/screen1.png")
    assert a.relative_path == "screenshots/screen1.png"


def test_attachment_name():
    a = _make_attachment(name="diagram.svg")
    assert a.name == "diagram.svg"


def test_attachment_suffix():
    a = _make_attachment(suffix=".svg")
    assert a.suffix == ".svg"


def test_attachment_size():
    a = _make_attachment(size=4096)
    assert a.size == 4096


def test_attachment_zero_byte_size():
    a = _make_attachment(size=0)
    assert a.size == 0
