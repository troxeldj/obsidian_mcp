"""
Tests for configuration models and helpers in obsidian_mcp.resources.config.

Covers:
  - LoggingConfig defaults and custom values
  - ServerConfig defaults and custom values
  - VaultConfig field assignment and Path coercion
  - SearchConfig defaults and custom values
  - ObsidianSettings construction via environment variables
  - configure_logging() return value and side effects
"""

import logging
from pathlib import Path
from unittest.mock import patch

from obsidian_mcp.resources.config import (
    LoggingConfig,
    ObsidianSettings,
    SearchConfig,
    ServerConfig,
    VaultConfig,
    configure_logging,
)

# ---------------------------------------------------------------------------
# LoggingConfig
# ---------------------------------------------------------------------------


def test_logging_config_defaults():
    """LoggingConfig has expected default level and format.

    Returns:
        None
    """
    cfg = LoggingConfig()
    assert cfg.level == "INFO"
    assert "%(asctime)s" in cfg.format


def test_logging_config_custom_level():
    """LoggingConfig accepts a custom log level string.

    Returns:
        None
    """
    cfg = LoggingConfig(level="DEBUG")
    assert cfg.level == "DEBUG"


def test_logging_config_custom_format():
    """LoggingConfig stores a user-supplied format string verbatim.

    Returns:
        None
    """
    fmt = "%(levelname)s - %(message)s"
    cfg = LoggingConfig(format=fmt)
    assert cfg.format == fmt


# ---------------------------------------------------------------------------
# ServerConfig
# ---------------------------------------------------------------------------


def test_server_config_defaults():
    """ServerConfig defaults to localhost on port 8000.

    Returns:
        None
    """
    cfg = ServerConfig()
    assert cfg.host == "127.0.0.1"
    assert cfg.port == 8000


def test_server_config_custom_values():
    """ServerConfig stores custom host and port values.

    Returns:
        None
    """
    cfg = ServerConfig(host="0.0.0.0", port=9090)
    assert cfg.host == "0.0.0.0"
    assert cfg.port == 9090


# ---------------------------------------------------------------------------
# VaultConfig
# ---------------------------------------------------------------------------


def test_vault_config_path_stored(tmp_path):
    """VaultConfig stores the provided vault Path.

    Args:
        tmp_path: pytest temporary directory fixture.

    Returns:
        None
    """
    cfg = VaultConfig(path=tmp_path)
    assert cfg.path == tmp_path


def test_vault_config_defaults_for_optional_flags(tmp_path):
    """VaultConfig enables wikilinks and frontmatter by default.

    Args:
        tmp_path: pytest temporary directory fixture.

    Returns:
        None
    """
    cfg = VaultConfig(path=tmp_path)
    assert cfg.enable_wikilinks is True
    assert cfg.enable_frontmatter is True


def test_vault_config_disabling_flags(tmp_path):
    """VaultConfig respects explicit False values for optional flags.

    Args:
        tmp_path: pytest temporary directory fixture.

    Returns:
        None
    """
    cfg = VaultConfig(path=tmp_path, enable_wikilinks=False, enable_frontmatter=False)
    assert cfg.enable_wikilinks is False
    assert cfg.enable_frontmatter is False


def test_vault_config_path_coercion_from_string(tmp_path):
    """VaultConfig coerces a string path to a Path object via pydantic.

    Args:
        tmp_path: pytest temporary directory fixture.

    Returns:
        None
    """
    cfg = VaultConfig(path=str(tmp_path))
    assert isinstance(cfg.path, Path)
    assert cfg.path == tmp_path


# ---------------------------------------------------------------------------
# SearchConfig
# ---------------------------------------------------------------------------


def test_search_config_defaults():
    """SearchConfig is enabled with max_results=100 by default.

    Returns:
        None
    """
    cfg = SearchConfig()
    assert cfg.enabled is True
    assert cfg.max_results == 100


def test_search_config_custom_values():
    """SearchConfig stores custom enabled and max_results values.

    Returns:
        None
    """
    cfg = SearchConfig(enabled=False, max_results=50)
    assert cfg.enabled is False
    assert cfg.max_results == 50


# ---------------------------------------------------------------------------
# ObsidianSettings
# ---------------------------------------------------------------------------


def test_obsidian_settings_construction_with_env_var(tmp_path, monkeypatch):
    """ObsidianSettings builds from OBSIDIAN_VAULT__PATH environment variable.

    Args:
        tmp_path: pytest temporary directory fixture.
        monkeypatch: pytest monkeypatch fixture.

    Returns:
        None

    Raises:
        ValidationError: If the required vault.path is missing or invalid.
    """
    monkeypatch.setenv("OBSIDIAN_VAULT__PATH", str(tmp_path))
    settings = ObsidianSettings(_env_file=None)
    assert settings.vault.path == tmp_path


def test_obsidian_settings_nested_search_config(tmp_path, monkeypatch):
    """ObsidianSettings exposes nested search config via OBSIDIAN_SEARCH__ prefix.

    Args:
        tmp_path: pytest temporary directory fixture.
        monkeypatch: pytest monkeypatch fixture.

    Returns:
        None
    """
    monkeypatch.setenv("OBSIDIAN_VAULT__PATH", str(tmp_path))
    monkeypatch.setenv("OBSIDIAN_SEARCH__MAX_RESULTS", "25")
    settings = ObsidianSettings(_env_file=None)
    assert settings.search.max_results == 25


def test_obsidian_settings_nested_server_config(tmp_path, monkeypatch):
    """ObsidianSettings exposes nested server config via OBSIDIAN_SERVER__ prefix.

    Args:
        tmp_path: pytest temporary directory fixture.
        monkeypatch: pytest monkeypatch fixture.

    Returns:
        None
    """
    monkeypatch.setenv("OBSIDIAN_VAULT__PATH", str(tmp_path))
    monkeypatch.setenv("OBSIDIAN_SERVER__PORT", "9001")
    settings = ObsidianSettings(_env_file=None)
    assert settings.server.port == 9001


# ---------------------------------------------------------------------------
# configure_logging
# ---------------------------------------------------------------------------


def test_configure_logging_returns_logger():
    """configure_logging returns a logging.Logger instance.

    Returns:
        None
    """
    logger = configure_logging()
    assert isinstance(logger, logging.Logger)


def test_configure_logging_logger_name():
    """configure_logging returns the 'obsidian_mcp' named logger.

    Returns:
        None
    """
    logger = configure_logging()
    assert logger.name == "obsidian_mcp"


def test_configure_logging_calls_basicconfig():
    """configure_logging calls logging.basicConfig with level and format kwargs.

    Returns:
        None
    """
    with patch("obsidian_mcp.resources.config.logging.basicConfig") as mock_basic:
        configure_logging()
        mock_basic.assert_called_once()
        kwargs = mock_basic.call_args.kwargs
        assert "level" in kwargs
        assert "format" in kwargs


# ---------------------------------------------------------------------------
# VaultConfig — attachment_path optional
# ---------------------------------------------------------------------------


def test_vault_config_attachment_path_defaults_to_none(tmp_path):
    """VaultConfig.attachment_path defaults to None when not provided."""
    cfg = VaultConfig(path=tmp_path)
    assert cfg.attachment_path is None


def test_vault_config_attachment_path_stored_when_provided(tmp_path):
    """VaultConfig stores attachment_path when explicitly supplied."""
    cfg = VaultConfig(path=tmp_path, attachment_path=tmp_path / "attachments")
    assert cfg.attachment_path == tmp_path / "attachments"
