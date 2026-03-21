"""GitUI API Module - Unified Python API for git operations.

This module provides a high-level API for all GitUI operations,
designed for use by CLI, GUI, and Web interfaces. All functions
return ToolResult for consistent error handling.

This module also provides OpenAI function-calling tool definitions
for AI-assisted git operations.
"""

from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from gitui.core import (
    GitRepository,
    ToolResult,
)


class GitUIAPI:
    """High-level API for GitUI operations.

    This class provides a unified interface for all git operations,
    wrapping GitRepository with additional convenience methods.
    All methods return ToolResult for consistent handling.
    """

    def __init__(self, repo_path: Optional[Path] = None) -> None:
        """Initialize the API.

        Args:
            repo_path: Path to the git repository. If None, will try to
                       find a repository in the current directory.
        """
        self._repo: Optional[GitRepository] = None
        self._path: Optional[Path] = repo_path

        if repo_path:
            self.open_repository(repo_path)

    def open_repository(self, path: Path) -> ToolResult:
        """Open a git repository.

        Args:
            path: Path to the repository.

        Returns:
            ToolResult indicating success or failure.
        """
        try:
            if self._repo is not None:
                self._repo.close()
            self._repo = GitRepository(path)
            self._path = Path(path)
            return ToolResult.ok({"path": str(path)})
        except Exception as e:
            return ToolResult.fail(f"Failed to open repository: {e}")

    def close_repository(self) -> ToolResult:
        """Close the current repository.

        Returns:
            ToolResult indicating success.
        """
        if self._repo is not None:
            self._repo.close()
        self._repo = None
        self._path = None
        return ToolResult.ok({"closed": True})

    def __del__(self) -> None:
        """Destructor to ensure proper cleanup."""
        self.close_repository()

    def _ensure_repo(self) -> GitRepository:
        """Ensure a repository is open.

        Raises:
            RuntimeError: If no repository is open.
        """
        if self._repo is None:
            raise RuntimeError("No repository open. Call open_repository() first.")
        return self._repo

    def get_status(self) -> ToolResult:
        """Get repository status.

        Returns:
            ToolResult containing StatusInfo.
        """
        try:
            return self._ensure_repo().get_status()
        except RuntimeError as e:
            return ToolResult.fail(str(e))

    def get_branches(self) -> ToolResult:
        """Get all branches.

        Returns:
            ToolResult containing list of BranchInfo.
        """
        try:
            return self._ensure_repo().get_branches()
        except RuntimeError as e:
            return ToolResult.fail(str(e))

    def create_branch(
        self, name: str, start_point: Optional[str] = None, checkout: bool = False
    ) -> ToolResult:
        """Create a new branch.

        Args:
            name: Branch name.
            start_point: Starting commit or branch.
            checkout: Checkout after creation.

        Returns:
            ToolResult indicating success or failure.
        """
        try:
            return self._ensure_repo().create_branch(name, start_point, checkout)
        except RuntimeError as e:
            return ToolResult.fail(str(e))

    def checkout_branch(self, name: str) -> ToolResult:
        """Checkout a branch.

        Args:
            name: Branch name.

        Returns:
            ToolResult indicating success or failure.
        """
        try:
            return self._ensure_repo().checkout_branch(name)
        except RuntimeError as e:
            return ToolResult.fail(str(e))

    def delete_branch(self, name: str, force: bool = False) -> ToolResult:
        """Delete a branch.

        Args:
            name: Branch name.
            force: Force delete unmerged branch.

        Returns:
            ToolResult indicating success or failure.
        """
        try:
            return self._ensure_repo().delete_branch(name, force)
        except RuntimeError as e:
            return ToolResult.fail(str(e))

    def rename_branch(self, old_name: str, new_name: str) -> ToolResult:
        """Rename a branch.

        Args:
            old_name: Current branch name.
            new_name: New branch name.

        Returns:
            ToolResult indicating success or failure.
        """
        try:
            return self._ensure_repo().rename_branch(old_name, new_name)
        except RuntimeError as e:
            return ToolResult.fail(str(e))

    def get_commits(
        self, branch: Optional[str] = None, limit: int = 100, skip: int = 0
    ) -> ToolResult:
        """Get commit history.

        Args:
            branch: Branch to get commits from.
            limit: Maximum commits.
            skip: Skip first N commits.

        Returns:
            ToolResult containing list of CommitInfo.
        """
        try:
            return self._ensure_repo().get_commits(branch, limit, skip)
        except RuntimeError as e:
            return ToolResult.fail(str(e))

    def get_commit_diff(self, commit_sha: str) -> ToolResult:
        """Get diff for a commit.

        Args:
            commit_sha: Commit SHA.

        Returns:
            ToolResult containing list of FileDiff.
        """
        try:
            return self._ensure_repo().get_commit_diff(commit_sha)
        except RuntimeError as e:
            return ToolResult.fail(str(e))

    def stage_files(self, paths: List[str]) -> ToolResult:
        """Stage files for commit.

        Args:
            paths: File paths to stage.

        Returns:
            ToolResult indicating success or failure.
        """
        try:
            return self._ensure_repo().stage_files(paths)
        except RuntimeError as e:
            return ToolResult.fail(str(e))

    def unstage_files(self, paths: List[str]) -> ToolResult:
        """Unstage files.

        Args:
            paths: File paths to unstage.

        Returns:
            ToolResult indicating success or failure.
        """
        try:
            return self._ensure_repo().unstage_files(paths)
        except RuntimeError as e:
            return ToolResult.fail(str(e))

    def commit(
        self,
        message: str,
        author: Optional[Tuple[str, str]] = None,
        allow_empty: bool = False,
    ) -> ToolResult:
        """Create a commit.

        Args:
            message: Commit message.
            author: Optional (name, email) author.
            allow_empty: Allow empty commit.

        Returns:
            ToolResult containing commit SHA.
        """
        try:
            return self._ensure_repo().commit(message, author, allow_empty)
        except RuntimeError as e:
            return ToolResult.fail(str(e))

    def amend_commit(self, message: Optional[str] = None) -> ToolResult:
        """Amend the last commit.

        Args:
            message: New commit message.

        Returns:
            ToolResult indicating success or failure.
        """
        try:
            return self._ensure_repo().amend_commit(message)
        except RuntimeError as e:
            return ToolResult.fail(str(e))

    def revert_commit(self, commit_sha: str, no_commit: bool = False) -> ToolResult:
        """Revert a commit.

        Args:
            commit_sha: Commit SHA.
            no_commit: Stage without committing.

        Returns:
            ToolResult indicating success or failure.
        """
        try:
            return self._ensure_repo().revert_commit(commit_sha, no_commit)
        except RuntimeError as e:
            return ToolResult.fail(str(e))

    def get_file_diff(self, path: str, staged: bool = False) -> ToolResult:
        """Get diff for a file.

        Args:
            path: File path.
            staged: Get staged diff.

        Returns:
            ToolResult containing FileDiff.
        """
        try:
            return self._ensure_repo().get_file_diff(path, staged)
        except RuntimeError as e:
            return ToolResult.fail(str(e))

    def discard_changes(self, paths: List[str]) -> ToolResult:
        """Discard local changes.

        Args:
            paths: File paths.

        Returns:
            ToolResult indicating success or failure.
        """
        try:
            return self._ensure_repo().discard_changes(paths)
        except RuntimeError as e:
            return ToolResult.fail(str(e))

    def get_remotes(self) -> ToolResult:
        """Get all remotes.

        Returns:
            ToolResult containing list of RemoteInfo.
        """
        try:
            return self._ensure_repo().get_remotes()
        except RuntimeError as e:
            return ToolResult.fail(str(e))

    def add_remote(self, name: str, url: str) -> ToolResult:
        """Add a remote.

        Args:
            name: Remote name.
            url: Remote URL.

        Returns:
            ToolResult indicating success or failure.
        """
        try:
            return self._ensure_repo().add_remote(name, url)
        except RuntimeError as e:
            return ToolResult.fail(str(e))

    def remove_remote(self, name: str) -> ToolResult:
        """Remove a remote.

        Args:
            name: Remote name.

        Returns:
            ToolResult indicating success or failure.
        """
        try:
            return self._ensure_repo().remove_remote(name)
        except RuntimeError as e:
            return ToolResult.fail(str(e))

    def fetch(
        self,
        remote: Optional[str] = None,
        branch: Optional[str] = None,
        prune: bool = True,
    ) -> ToolResult:
        """Fetch from remote.

        Args:
            remote: Remote name.
            branch: Branch name.
            prune: Prune deleted branches.

        Returns:
            ToolResult indicating success or failure.
        """
        try:
            return self._ensure_repo().fetch(remote, branch, prune)
        except RuntimeError as e:
            return ToolResult.fail(str(e))

    def pull(
        self,
        remote: Optional[str] = None,
        branch: Optional[str] = None,
        rebase: bool = False,
    ) -> ToolResult:
        """Pull from remote.

        Args:
            remote: Remote name.
            branch: Branch name.
            rebase: Use rebase.

        Returns:
            ToolResult indicating success or failure.
        """
        try:
            return self._ensure_repo().pull(remote, branch, rebase)
        except RuntimeError as e:
            return ToolResult.fail(str(e))

    def push(
        self,
        remote: Optional[str] = None,
        branch: Optional[str] = None,
        set_upstream: bool = False,
        force: bool = False,
    ) -> ToolResult:
        """Push to remote.

        Args:
            remote: Remote name.
            branch: Branch name.
            set_upstream: Set upstream.
            force: Force push.

        Returns:
            ToolResult indicating success or failure.
        """
        try:
            return self._ensure_repo().push(remote, branch, set_upstream, force)
        except RuntimeError as e:
            return ToolResult.fail(str(e))

    def merge(
        self, branch: str, no_ff: bool = False, message: Optional[str] = None
    ) -> ToolResult:
        """Merge a branch.

        Args:
            branch: Branch to merge.
            no_ff: No fast-forward.
            message: Merge message.

        Returns:
            ToolResult indicating success or failure.
        """
        try:
            return self._ensure_repo().merge(branch, no_ff, message)
        except RuntimeError as e:
            return ToolResult.fail(str(e))

    def abort_merge(self) -> ToolResult:
        """Abort merge.

        Returns:
            ToolResult indicating success or failure.
        """
        try:
            return self._ensure_repo().abort_merge()
        except RuntimeError as e:
            return ToolResult.fail(str(e))

    def rebase(self, onto: str, branch: Optional[str] = None) -> ToolResult:
        """Rebase.

        Args:
            onto: Target branch/commit.
            branch: Branch to rebase.

        Returns:
            ToolResult indicating success or failure.
        """
        try:
            return self._ensure_repo().rebase(onto, branch)
        except RuntimeError as e:
            return ToolResult.fail(str(e))

    def abort_rebase(self) -> ToolResult:
        """Abort rebase.

        Returns:
            ToolResult indicating success or failure.
        """
        try:
            return self._ensure_repo().abort_rebase()
        except RuntimeError as e:
            return ToolResult.fail(str(e))

    def continue_rebase(self) -> ToolResult:
        """Continue rebase.

        Returns:
            ToolResult indicating success or failure.
        """
        try:
            return self._ensure_repo().continue_rebase()
        except RuntimeError as e:
            return ToolResult.fail(str(e))

    def get_stashes(self) -> ToolResult:
        """Get all stashes.

        Returns:
            ToolResult containing list of StashInfo.
        """
        try:
            return self._ensure_repo().get_stashes()
        except RuntimeError as e:
            return ToolResult.fail(str(e))

    def stash(
        self, message: Optional[str] = None, include_untracked: bool = False
    ) -> ToolResult:
        """Stash changes.

        Args:
            message: Stash message.
            include_untracked: Include untracked files.

        Returns:
            ToolResult indicating success or failure.
        """
        try:
            return self._ensure_repo().stash(message, include_untracked)
        except RuntimeError as e:
            return ToolResult.fail(str(e))

    def pop_stash(self, index: int = 0) -> ToolResult:
        """Pop stash.

        Args:
            index: Stash index.

        Returns:
            ToolResult indicating success or failure.
        """
        try:
            return self._ensure_repo().pop_stash(index)
        except RuntimeError as e:
            return ToolResult.fail(str(e))

    def apply_stash(self, index: int = 0) -> ToolResult:
        """Apply stash.

        Args:
            index: Stash index.

        Returns:
            ToolResult indicating success or failure.
        """
        try:
            return self._ensure_repo().apply_stash(index)
        except RuntimeError as e:
            return ToolResult.fail(str(e))

    def drop_stash(self, index: int = 0) -> ToolResult:
        """Drop stash.

        Args:
            index: Stash index.

        Returns:
            ToolResult indicating success or failure.
        """
        try:
            return self._ensure_repo().drop_stash(index)
        except RuntimeError as e:
            return ToolResult.fail(str(e))

    def get_tags(self) -> ToolResult:
        """Get all tags.

        Returns:
            ToolResult containing tag information.
        """
        try:
            return self._ensure_repo().get_tags()
        except RuntimeError as e:
            return ToolResult.fail(str(e))

    def create_tag(
        self, name: str, message: Optional[str] = None, commit: Optional[str] = None
    ) -> ToolResult:
        """Create a tag.

        Args:
            name: Tag name.
            message: Tag message.
            commit: Commit to tag.

        Returns:
            ToolResult indicating success or failure.
        """
        try:
            return self._ensure_repo().create_tag(name, message, commit)
        except RuntimeError as e:
            return ToolResult.fail(str(e))

    def delete_tag(self, name: str) -> ToolResult:
        """Delete a tag.

        Args:
            name: Tag name.

        Returns:
            ToolResult indicating success or failure.
        """
        try:
            return self._ensure_repo().delete_tag(name)
        except RuntimeError as e:
            return ToolResult.fail(str(e))

    def reset(self, mode: str = "mixed", commit: str = "HEAD") -> ToolResult:
        """Reset.

        Args:
            mode: Reset mode (soft, mixed, hard).
            commit: Target commit.

        Returns:
            ToolResult indicating success or failure.
        """
        try:
            return self._ensure_repo().reset(mode, commit)
        except RuntimeError as e:
            return ToolResult.fail(str(e))

    def cherry_pick(self, commit_sha: str, no_commit: bool = False) -> ToolResult:
        """Cherry-pick a commit.

        Args:
            commit_sha: Commit SHA.
            no_commit: Stage without committing.

        Returns:
            ToolResult indicating success or failure.
        """
        try:
            return self._ensure_repo().cherry_pick(commit_sha, no_commit)
        except RuntimeError as e:
            return ToolResult.fail(str(e))

    def blame(self, path: str) -> ToolResult:
        """Get blame for a file.

        Args:
            path: File path.

        Returns:
            ToolResult containing blame information.
        """
        try:
            return self._ensure_repo().blame(path)
        except RuntimeError as e:
            return ToolResult.fail(str(e))

    def log(self, path: Optional[str] = None, limit: int = 100) -> ToolResult:
        """Get log.

        Args:
            path: File path.
            limit: Max commits.

        Returns:
            ToolResult containing commit history.
        """
        try:
            return self._ensure_repo().log(path, limit)
        except RuntimeError as e:
            return ToolResult.fail(str(e))

    def search_commits(self, query: str, field: str = "message") -> ToolResult:
        """Search commits.

        Args:
            query: Search query.
            field: Field to search.

        Returns:
            ToolResult containing matching commits.
        """
        try:
            return self._ensure_repo().search_commits(query, field)
        except RuntimeError as e:
            return ToolResult.fail(str(e))

    @staticmethod
    def clone(url: str, path: str, **kwargs: Any) -> ToolResult:
        """Clone a repository.

        Args:
            url: Repository URL.
            path: Local path.
            **kwargs: Additional clone arguments.

        Returns:
            ToolResult indicating success or failure.
        """
        try:
            repo = GitRepository.clone(url, path, **kwargs)
            return ToolResult.ok({"path": str(repo.path)})
        except Exception as e:
            return ToolResult.fail(f"Failed to clone: {e}")

    @staticmethod
    def init(path: str, bare: bool = False) -> ToolResult:
        """Initialize a new repository.

        Args:
            path: Repository path.
            bare: Create bare repository.

        Returns:
            ToolResult indicating success or failure.
        """
        try:
            repo = GitRepository.init(path, bare=bare)
            return ToolResult.ok({"path": str(repo.path)})
        except Exception as e:
            return ToolResult.fail(f"Failed to initialize: {e}")


OPENAI_TOOLS: List[Dict[str, Any]] = [
    {
        "type": "function",
        "function": {
            "name": "git_status",
            "description": "Get the current status of the git repository",
            "parameters": {
                "type": "object",
                "properties": {},
                "required": [],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "git_branch_list",
            "description": "List all branches in the repository",
            "parameters": {
                "type": "object",
                "properties": {},
                "required": [],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "git_branch_create",
            "description": "Create a new branch",
            "parameters": {
                "type": "object",
                "properties": {
                    "name": {
                        "type": "string",
                        "description": "Name for the new branch",
                    },
                    "start_point": {
                        "type": "string",
                        "description": "Commit or branch to start from (optional)",
                    },
                    "checkout": {
                        "type": "boolean",
                        "description": "Checkout the new branch after creation",
                    },
                },
                "required": ["name"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "git_checkout",
            "description": "Checkout a branch",
            "parameters": {
                "type": "object",
                "properties": {
                    "branch": {
                        "type": "string",
                        "description": "Branch name to checkout",
                    },
                },
                "required": ["branch"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "git_commit",
            "description": "Create a commit with staged changes",
            "parameters": {
                "type": "object",
                "properties": {
                    "message": {
                        "type": "string",
                        "description": "Commit message",
                    },
                },
                "required": ["message"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "git_stage",
            "description": "Stage files for commit",
            "parameters": {
                "type": "object",
                "properties": {
                    "paths": {
                        "type": "array",
                        "items": {"type": "string"},
                        "description": "List of file paths to stage",
                    },
                },
                "required": ["paths"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "git_unstage",
            "description": "Unstage files",
            "parameters": {
                "type": "object",
                "properties": {
                    "paths": {
                        "type": "array",
                        "items": {"type": "string"},
                        "description": "List of file paths to unstage",
                    },
                },
                "required": ["paths"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "git_log",
            "description": "Get commit history",
            "parameters": {
                "type": "object",
                "properties": {
                    "branch": {
                        "type": "string",
                        "description": "Branch to get commits from (optional)",
                    },
                    "limit": {
                        "type": "integer",
                        "description": "Maximum number of commits",
                    },
                },
                "required": [],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "git_pull",
            "description": "Pull changes from remote",
            "parameters": {
                "type": "object",
                "properties": {
                    "remote": {
                        "type": "string",
                        "description": "Remote name (optional)",
                    },
                    "branch": {
                        "type": "string",
                        "description": "Branch name (optional)",
                    },
                    "rebase": {
                        "type": "boolean",
                        "description": "Use rebase instead of merge",
                    },
                },
                "required": [],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "git_push",
            "description": "Push changes to remote",
            "parameters": {
                "type": "object",
                "properties": {
                    "remote": {
                        "type": "string",
                        "description": "Remote name (optional)",
                    },
                    "branch": {
                        "type": "string",
                        "description": "Branch name (optional)",
                    },
                    "set_upstream": {
                        "type": "boolean",
                        "description": "Set upstream for the branch",
                    },
                    "force": {
                        "type": "boolean",
                        "description": "Force push",
                    },
                },
                "required": [],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "git_fetch",
            "description": "Fetch changes from remote",
            "parameters": {
                "type": "object",
                "properties": {
                    "remote": {
                        "type": "string",
                        "description": "Remote name (optional)",
                    },
                    "prune": {
                        "type": "boolean",
                        "description": "Prune deleted remote branches",
                    },
                },
                "required": [],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "git_merge",
            "description": "Merge a branch into the current branch",
            "parameters": {
                "type": "object",
                "properties": {
                    "branch": {
                        "type": "string",
                        "description": "Branch to merge",
                    },
                    "no_ff": {
                        "type": "boolean",
                        "description": "Create a merge commit (no fast-forward)",
                    },
                },
                "required": ["branch"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "git_rebase",
            "description": "Rebase the current branch",
            "parameters": {
                "type": "object",
                "properties": {
                    "onto": {
                        "type": "string",
                        "description": "Branch or commit to rebase onto",
                    },
                },
                "required": ["onto"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "git_stash",
            "description": "Stash current changes",
            "parameters": {
                "type": "object",
                "properties": {
                    "message": {
                        "type": "string",
                        "description": "Stash message (optional)",
                    },
                    "include_untracked": {
                        "type": "boolean",
                        "description": "Include untracked files",
                    },
                },
                "required": [],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "git_stash_pop",
            "description": "Pop the most recent stash",
            "parameters": {
                "type": "object",
                "properties": {
                    "index": {
                        "type": "integer",
                        "description": "Stash index to pop",
                    },
                },
                "required": [],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "git_clone",
            "description": "Clone a repository",
            "parameters": {
                "type": "object",
                "properties": {
                    "url": {
                        "type": "string",
                        "description": "Repository URL",
                    },
                    "path": {
                        "type": "string",
                        "description": "Local path to clone to",
                    },
                },
                "required": ["url", "path"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "git_init",
            "description": "Initialize a new git repository",
            "parameters": {
                "type": "object",
                "properties": {
                    "path": {
                        "type": "string",
                        "description": "Path for the new repository",
                    },
                    "bare": {
                        "type": "boolean",
                        "description": "Create a bare repository",
                    },
                },
                "required": ["path"],
            },
        },
    },
]


def execute_tool_call(
    api: GitUIAPI, name: str, arguments: Dict[str, Any]
) -> ToolResult:
    """Execute a tool call by name with the given arguments.

    This function maps OpenAI function names to API methods,
    enabling AI assistants to perform git operations.

    Args:
        api: GitUIAPI instance.
        name: Tool function name.
        arguments: Function arguments.

    Returns:
        ToolResult from the operation.
    """

    def _req(key: str) -> Any:
        val = arguments.get(key)
        if val is None:
            raise ValueError(f"Missing required argument: {key}")
        return val

    tool_map: Dict[str, Any] = {
        "git_status": lambda: api.get_status(),
        "git_branch_list": lambda: api.get_branches(),
        "git_branch_create": lambda: api.create_branch(
            _req("name"),
            arguments.get("start_point"),
            arguments.get("checkout", False),
        ),
        "git_checkout": lambda: api.checkout_branch(_req("branch")),
        "git_commit": lambda: api.commit(_req("message")),
        "git_stage": lambda: api.stage_files(arguments.get("paths", [])),
        "git_unstage": lambda: api.unstage_files(arguments.get("paths", [])),
        "git_log": lambda: api.get_commits(
            arguments.get("branch"),
            arguments.get("limit", 100),
        ),
        "git_pull": lambda: api.pull(
            arguments.get("remote"),
            arguments.get("branch"),
            arguments.get("rebase", False),
        ),
        "git_push": lambda: api.push(
            arguments.get("remote"),
            arguments.get("branch"),
            arguments.get("set_upstream", False),
            arguments.get("force", False),
        ),
        "git_fetch": lambda: api.fetch(
            arguments.get("remote"),
            prune=arguments.get("prune", True),
        ),
        "git_merge": lambda: api.merge(
            _req("branch"),
            arguments.get("no_ff", False),
        ),
        "git_rebase": lambda: api.rebase(_req("onto")),
        "git_stash": lambda: api.stash(
            arguments.get("message"),
            arguments.get("include_untracked", False),
        ),
        "git_stash_pop": lambda: api.pop_stash(arguments.get("index", 0)),
        "git_clone": lambda: GitUIAPI.clone(
            _req("url"),
            _req("path"),
        ),
        "git_init": lambda: GitUIAPI.init(
            _req("path"),
            arguments.get("bare", False),
        ),
    }

    if name not in tool_map:
        return ToolResult.fail(f"Unknown tool: {name}")

    try:
        return tool_map[name]()
    except Exception as e:
        return ToolResult.fail(f"Tool execution failed: {e}")
