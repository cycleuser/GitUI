"""Tests for GitUI core module."""

from pathlib import Path

import pytest

from gitui.core import (
    FileStatus,
    GitRepository,
    GitUIError,
    RepositoryNotFoundError,
    ToolResult,
)


class TestToolResult:
    """Tests for ToolResult class."""

    def test_ok_creates_success_result(self) -> None:
        result = ToolResult.ok({"key": "value"})
        assert result.success is True
        assert result.data == {"key": "value"}
        assert result.error is None

    def test_fail_creates_error_result(self) -> None:
        result = ToolResult.fail("Error message")
        assert result.success is False
        assert result.data is None
        assert result.error == "Error message"

    def test_to_dict(self) -> None:
        result = ToolResult.ok("data", key="value")
        d = result.to_dict()
        assert d["success"] is True
        assert d["data"] == "data"
        assert d["metadata"]["key"] == "value"


class TestGitRepository:
    """Tests for GitRepository class."""

    def test_init_opens_existing_repo(self, temp_repo: Path) -> None:
        repo = GitRepository(temp_repo)
        assert repo.path == temp_repo

    def test_init_raises_for_non_repo(self, tmp_path: Path) -> None:
        with pytest.raises(RepositoryNotFoundError):
            GitRepository(tmp_path)

    def test_get_status(self, repo: GitRepository) -> None:
        result = repo.get_status()
        assert result.success is True
        assert result.data.is_clean is True
        assert result.data.branch == "main" or result.data.branch == "master"

    def test_get_branches(self, repo: GitRepository) -> None:
        result = repo.get_branches()
        assert result.success is True
        branches = result.data
        assert len(branches) >= 1
        assert any(b.is_current for b in branches)

    def test_create_and_checkout_branch(self, repo: GitRepository) -> None:
        result = repo.create_branch("test-branch", checkout=True)
        assert result.success is True

        branches_result = repo.get_branches()
        assert branches_result.success is True
        branch_names = [b.name for b in branches_result.data]
        assert "test-branch" in branch_names

    def test_commit(self, repo: GitRepository) -> None:
        test_file = repo.path / "new_file.txt"
        test_file.write_text("New content")

        stage_result = repo.stage_files(["new_file.txt"])
        assert stage_result.success is True

        commit_result = repo.commit("Add new file")
        assert commit_result.success is True
        assert "sha" in commit_result.data

    def test_get_commits(self, repo: GitRepository) -> None:
        result = repo.get_commits()
        assert result.success is True
        commits = result.data
        assert len(commits) >= 1
        assert commits[0].message.strip() == "Initial commit"

    def test_stash_operations(self, repo: GitRepository) -> None:
        test_file = repo.path / "test.txt"
        test_file.write_text("Modified content")

        stash_result = repo.stash(message="Test stash")
        assert stash_result.success is True

        list_result = repo.get_stashes()
        assert list_result.success is True
        assert len(list_result.data) >= 1

    def test_tag_operations(self, repo: GitRepository) -> None:
        create_result = repo.create_tag("v1.0.0", message="Version 1.0.0")
        assert create_result.success is True

        list_result = repo.get_tags()
        assert list_result.success is True
        tag_names = [t["name"] for t in list_result.data]
        assert "v1.0.0" in tag_names

        delete_result = repo.delete_tag("v1.0.0")
        assert delete_result.success is True


class TestFileStatus:
    """Tests for FileStatus enum."""

    def test_status_values(self) -> None:
        assert FileStatus.NEW.value == "new"
        assert FileStatus.MODIFIED.value == "modified"
        assert FileStatus.DELETED.value == "deleted"
        assert FileStatus.RENAMED.value == "renamed"
        assert FileStatus.UNTRACKED.value == "untracked"
