"""
Integration test configuration.

Sets OBSIDIAN_VAULT__PATH before any obsidian_mcp imports so pydantic-settings
resolves it at class instantiation time.
"""

import os
from pathlib import Path

SAMPLE_VAULT = Path(__file__).parent.parent / "fixtures" / "sample_vault"

os.environ.setdefault("OBSIDIAN_VAULT__PATH", str(SAMPLE_VAULT))

import pytest  # noqa: E402

from obsidian_mcp.services.obsidian_service import ObsidianService  # noqa: E402


@pytest.fixture(scope="session")
def sample_vault_path() -> Path:
    """Absolute path to the static sample vault fixture."""
    assert SAMPLE_VAULT.is_dir(), f"Sample vault not found: {SAMPLE_VAULT}"
    return SAMPLE_VAULT


@pytest.fixture(scope="session")
def service(sample_vault_path: Path) -> ObsidianService:
    """Real ObsidianService wired to the sample vault — no mocks."""
    svc = ObsidianService()
    svc._vault_path = sample_vault_path
    return svc
