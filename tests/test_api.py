"""Tests for GitUI API module."""

from pathlib import Path

import pytest

from gitui.api import GitUIAPI, ToolResult, execute_tool_call, OPENAI_TOOLS


class TestGitUIAPI:
    """Tests for GitUIAPI class."""

    def test_open_repository(self, temp_repo: Path) -> None:
        api = GitUIAPI()
        result = api.open_repository(temp_repo)
        assert result.success is True

    def test_get_status(self, api: GitUIAPI) -> None:
        result = api.get_status()
        assert result.success is True
        assert result.data is not None

    def test_get_branches(self, api: GitUIAPI) -> None:
        result = api.get_branches()
        assert result.success is True
        assert len(result.data) >= 1

    def test_create_branch(self, api: GitUIAPI) -> None:
        result = api.create_branch("api-test-branch", checkout=False)
        assert result.success is True

    def test_checkout_branch(self, api: GitUIAPI) -> None:
        api.create_branch("checkout-test", checkout=False)
        result = api.checkout_branch("checkout-test")
        assert result.success is True

    def test_get_commits(self, api: GitUIAPI) -> None:
        result = api.get_commits(limit=10)
        assert result.success is True
        assert len(result.data) >= 1

    def test_stage_and_commit(self, api: GitUIAPI, temp_repo: Path) -> None:
        test_file = temp_repo / "api_test.txt"
        test_file.write_text("API test content")

        stage_result = api.stage_files(["api_test.txt"])
        assert stage_result.success is True

        commit_result = api.commit("API test commit")
        assert commit_result.success is True

    def test_stash_operations(self, api: GitUIAPI, temp_repo: Path) -> None:
        test_file = temp_repo / "stash_test.txt"
        test_file.write_text("Stash test content")

        stash_result = api.stash(message="Test stash")
        assert stash_result.success is True

        list_result = api.get_stashes()
        assert list_result.success is True

    def test_tag_operations(self, api: GitUIAPI) -> None:
        create_result = api.create_tag("api-v1.0", message="API version 1.0")
        assert create_result.success is True

        list_result = api.get_tags()
        assert list_result.success is True
        tag_names = [t["name"] for t in list_result.data]
        assert "api-v1.0" in tag_names

        delete_result = api.delete_tag("api-v1.0")
        assert delete_result.success is True

    def test_clone_static_method(self, tmp_path: Path) -> None:
        pass

    def test_init_static_method(self, tmp_path: Path) -> None:
        init_path = tmp_path / "new_repo"
        result = GitUIAPI.init(str(init_path))
        assert result.success is True
        assert (init_path / ".git").exists()


class TestOpenAITools:
    """Tests for OpenAI function-calling tools."""

    def test_tools_defined(self) -> None:
        assert len(OPENAI_TOOLS) > 0
        tool_names = [t["function"]["name"] for t in OPENAI_TOOLS]
        assert "git_status" in tool_names
        assert "git_commit" in tool_names
        assert "git_push" in tool_names
        assert "git_pull" in tool_names

    def test_execute_tool_call_status(self, api: GitUIAPI) -> None:
        result = execute_tool_call(api, "git_status", {})
        assert result.success is True

    def test_execute_tool_call_branch_list(self, api: GitUIAPI) -> None:
        result = execute_tool_call(api, "git_branch_list", {})
        assert result.success is True

    def test_execute_tool_call_create_branch(self, api: GitUIAPI) -> None:
        result = execute_tool_call(api, "git_branch_create", {
            "name": "tool-test-branch",
            "checkout": False,
        })
        assert result.success is True

    def test_execute_tool_call_log(self, api: GitUIAPI) -> None:
        result = execute_tool_call(api, "git_log", {"limit": 5})
        assert result.success is True

    def test_execute_tool_call_unknown_tool(self, api: GitUIAPI) -> None:
        result = execute_tool_call(api, "unknown_tool", {})
        assert result.success is False
        assert "Unknown tool" in result.error