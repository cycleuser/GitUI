"""Pytest fixtures for GitUI tests."""

import subprocess
from pathlib import Path
from typing import Generator

import pytest

from gitui.api import GitUIAPI
from gitui.core import GitRepository


@pytest.fixture
def temp_repo(tmp_path: Path) -> Generator[Path, None, None]:
    """Create a temporary git repository for testing."""
    repo_path = tmp_path / "test_repo"
    repo_path.mkdir()

    subprocess.run(["git", "init"], cwd=repo_path, check=True, capture_output=True)
    subprocess.run(["git", "config", "user.email", "test@example.com"],
                   cwd=repo_path, check=True, capture_output=True)
    subprocess.run(["git", "config", "user.name", "Test User"],
                   cwd=repo_path, check=True, capture_output=True)

    test_file = repo_path / "test.txt"
    test_file.write_text("Hello, World!")

    subprocess.run(["git", "add", "test.txt"], cwd=repo_path, check=True, capture_output=True)
    subprocess.run(["git", "commit", "-m", "Initial commit"],
                   cwd=repo_path, check=True, capture_output=True)

    yield repo_path


@pytest.fixture
def api(temp_repo: Path) -> GitUIAPI:
    """Create a GitUIAPI instance with a temporary repository."""
    api = GitUIAPI(temp_repo)
    return api


@pytest.fixture
def repo(temp_repo: Path) -> GitRepository:
    """Create a GitRepository instance with a temporary repository."""
    return GitRepository(temp_repo)