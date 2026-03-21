"""GitUI Core Module - Git operations and business logic.

This module provides the core functionality for GitUI, including:
- ToolResult pattern for consistent API responses
- GitRepository class for all git operations
- Branch, commit, stash, and remote management
- File status tracking and diff operations
"""

from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from git import Actor, Commit, Diff, GitCommandError, Head, Repo, TagReference
from git.exc import InvalidGitRepositoryError
from git.types import PathLike


class GitUIError(Exception):
    """Base exception for GitUI errors."""

    pass


class RepositoryNotFoundError(GitUIError):
    """Raised when a git repository cannot be found."""

    pass


class GitOperationError(GitUIError):
    """Raised when a git operation fails."""

    pass


class MergeConflictError(GitUIError):
    """Raised when a merge conflict occurs."""

    pass


class FileStatus(Enum):
    """Git file status types."""

    NEW = "new"
    MODIFIED = "modified"
    DELETED = "deleted"
    RENAMED = "renamed"
    COPIED = "copied"
    UNTRACKED = "untracked"
    IGNORED = "ignored"
    CONFLICTED = "conflicted"


@dataclass
class ToolResult:
    """Unified result type for all GitUI operations.

    All API functions return ToolResult to provide consistent
    success/failure handling and metadata.
    """

    success: bool
    data: Any = None
    error: Optional[str] = None
    metadata: Dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> Dict[str, Any]:
        """Convert result to dictionary for JSON serialization."""
        return {
            "success": self.success,
            "data": self.data,
            "error": self.error,
            "metadata": self.metadata,
        }

    @classmethod
    def ok(cls, data: Any = None, **metadata: Any) -> "ToolResult":
        """Create a successful result."""
        return cls(success=True, data=data, metadata=metadata)

    @classmethod
    def fail(cls, error: str, **metadata: Any) -> "ToolResult":
        """Create a failed result."""
        return cls(success=False, error=error, metadata=metadata)


@dataclass
class FileDiff:
    """Represents a diff for a single file."""

    path: str
    old_path: Optional[str]
    status: FileStatus
    additions: int
    deletions: int
    diff_text: str

    def to_dict(self) -> Dict[str, Any]:
        return {
            "path": self.path,
            "old_path": self.old_path,
            "status": self.status.value,
            "additions": self.additions,
            "deletions": self.deletions,
            "diff_text": self.diff_text,
        }


@dataclass
class BranchInfo:
    """Information about a git branch."""

    name: str
    is_current: bool
    is_remote: bool
    upstream: Optional[str]
    ahead: int
    behind: int
    last_commit: Optional[datetime]
    last_commit_message: Optional[str]

    def to_dict(self) -> Dict[str, Any]:
        return {
            "name": self.name,
            "is_current": self.is_current,
            "is_remote": self.is_remote,
            "upstream": self.upstream,
            "ahead": self.ahead,
            "behind": self.behind,
            "last_commit": self.last_commit.isoformat() if self.last_commit else None,
            "last_commit_message": self.last_commit_message,
        }


@dataclass
class CommitInfo:
    """Information about a git commit."""

    sha: str
    short_sha: str
    message: str
    author: str
    author_email: str
    date: datetime
    parents: List[str]
    branches: List[str]
    tags: List[str]

    def to_dict(self) -> Dict[str, Any]:
        return {
            "sha": self.sha,
            "short_sha": self.short_sha,
            "message": self.message,
            "author": self.author,
            "author_email": self.author_email,
            "date": self.date.isoformat(),
            "parents": self.parents,
            "branches": self.branches,
            "tags": self.tags,
        }


@dataclass
class StashInfo:
    """Information about a git stash."""

    index: int
    message: str
    branch: Optional[str]
    commit_sha: str

    def to_dict(self) -> Dict[str, Any]:
        return {
            "index": self.index,
            "message": self.message,
            "branch": self.branch,
            "commit_sha": self.commit_sha,
        }


@dataclass
class RemoteInfo:
    """Information about a git remote."""

    name: str
    url: str
    fetch_url: str
    push_url: str

    def to_dict(self) -> Dict[str, Any]:
        return {
            "name": self.name,
            "url": self.url,
            "fetch_url": self.fetch_url,
            "push_url": self.push_url,
        }


@dataclass
class StatusInfo:
    """Complete repository status information."""

    branch: str
    is_clean: bool
    is_rebasing: bool
    is_merging: bool
    is_bisecting: bool
    staged_files: List[Tuple[str, FileStatus]]
    unstaged_files: List[Tuple[str, FileStatus]]
    untracked_files: List[str]
    conflicted_files: List[str]
    ahead: int
    behind: int

    def to_dict(self) -> Dict[str, Any]:
        return {
            "branch": self.branch,
            "is_clean": self.is_clean,
            "is_rebasing": self.is_rebasing,
            "is_merging": self.is_merging,
            "is_bisecting": self.is_bisecting,
            "staged_files": [(p, s.value) for p, s in self.staged_files],
            "unstaged_files": [(p, s.value) for p, s in self.unstaged_files],
            "untracked_files": self.untracked_files,
            "conflicted_files": self.conflicted_files,
            "ahead": self.ahead,
            "behind": self.behind,
        }


class GitRepository:
    """Main class for git repository operations.

    Provides a high-level interface for all common git operations
    including branching, committing, merging, rebasing, and remote management.
    """

    def __init__(self, path: PathLike) -> None:
        """Initialize the repository.

        Args:
            path: Path to the git repository root.

        Raises:
            RepositoryNotFoundError: If path is not a git repository.
        """
        self.path = Path(path)
        self._repo: Optional[Repo] = None
        try:
            self._repo = Repo(path)
        except (GitCommandError, InvalidGitRepositoryError) as e:
            raise RepositoryNotFoundError(f"Not a git repository: {path}") from e

    def close(self) -> None:
        """Close the repository and release resources."""
        if self._repo is not None:
            try:
                self._repo.close()
            except Exception:
                pass
            self._repo = None

    def __del__(self) -> None:
        """Destructor to ensure proper cleanup."""
        self.close()

    def __enter__(self) -> "GitRepository":
        """Context manager entry."""
        return self

    def __exit__(self, exc_type: Any, exc_val: Any, exc_tb: Any) -> None:
        """Context manager exit."""
        self.close()

    def _ensure_repo(self) -> Repo:
        """Ensure repository is open and return it."""
        if self._repo is None:
            raise RuntimeError("Repository has been closed")
        return self._repo

    @classmethod
    def clone(cls, url: str, path: PathLike, **kwargs: Any) -> "GitRepository":
        """Clone a repository from a URL.

        Args:
            url: The repository URL to clone from.
            path: The local path to clone to.
            **kwargs: Additional arguments for git clone.

        Returns:
            A new GitRepository instance for the cloned repo.
        """
        repo = Repo.clone_from(url, path, **kwargs)
        return cls(path)

    @classmethod
    def init(cls, path: PathLike, bare: bool = False) -> "GitRepository":
        """Initialize a new git repository.

        Args:
            path: Path for the new repository.
            bare: If True, create a bare repository.

        Returns:
            A new GitRepository instance.
        """
        repo = Repo.init(path, bare=bare)
        return cls(path)

    def get_status(self) -> ToolResult:
        """Get complete repository status.

        Returns:
            ToolResult containing StatusInfo.
        """
        try:
            branch = self._repo.active_branch.name
        except (TypeError, AttributeError):
            branch = "HEAD"

        is_clean = not bool(self._repo.is_dirty(untracked_files=True))

        git_dir = Path(self._repo.git_dir)
        is_rebasing = (git_dir / "rebase-merge").exists() or (
            git_dir / "rebase-apply"
        ).exists()
        is_merging = (git_dir / "MERGE_HEAD").exists()
        is_bisecting = (git_dir / "BISECT_LOG").exists()

        staged_files: List[Tuple[str, FileStatus]] = []
        for item in self._repo.index.diff("HEAD"):
            status = self._get_diff_status(item)
            staged_files.append((item.a_path, status))

        unstaged_files: List[Tuple[str, FileStatus]] = []
        for item in self._repo.index.diff(None):
            status = self._get_diff_status(item)
            unstaged_files.append((item.a_path, status))

        untracked_files = [str(f) for f in self._repo.untracked_files]

        conflicted_files = []
        if is_merging:
            for path, entries in self._repo.index.unmerged_blobs().items():
                if len(entries) > 1:
                    conflicted_files.append(path)

        ahead, behind = self._get_ahead_behind()

        status_info = StatusInfo(
            branch=branch,
            is_clean=is_clean,
            is_rebasing=is_rebasing,
            is_merging=is_merging,
            is_bisecting=is_bisecting,
            staged_files=staged_files,
            unstaged_files=unstaged_files,
            untracked_files=untracked_files,
            conflicted_files=conflicted_files,
            ahead=ahead,
            behind=behind,
        )
        return ToolResult.ok(status_info)

    def _get_diff_status(self, diff: Diff) -> FileStatus:
        """Determine file status from a Diff object."""
        if diff.new_file:
            return FileStatus.NEW
        elif diff.deleted_file:
            return FileStatus.DELETED
        elif diff.renamed_file:
            return FileStatus.RENAMED
        elif diff.copied_file:
            return FileStatus.COPIED
        else:
            return FileStatus.MODIFIED

    def _get_ahead_behind(self) -> Tuple[int, int]:
        """Get ahead/behind counts for current branch."""
        try:
            branch = self._repo.active_branch
            tracking = branch.tracking_branch()
            if tracking:
                ahead = sum(1 for _ in self._repo.iter_commits(f"{tracking}..{branch}"))
                behind = sum(
                    1 for _ in self._repo.iter_commits(f"{branch}..{tracking}")
                )
                return ahead, behind
        except (TypeError, AttributeError, GitCommandError):
            pass
        return 0, 0

    def get_branches(self) -> ToolResult:
        """Get all branches in the repository.

        Returns:
            ToolResult containing list of BranchInfo.
        """
        branches: List[BranchInfo] = []
        current_branch = None

        try:
            current_branch = self._repo.active_branch.name
        except (TypeError, AttributeError):
            pass

        for branch in self._repo.branches:
            info = self._create_branch_info(branch, current_branch or "", False)
            branches.append(info)

        try:
            for ref in self._repo.remote().refs:
                name = ref.name
                info = BranchInfo(
                    name=name,
                    is_current=name == current_branch,
                    is_remote=True,
                    upstream=None,
                    ahead=0,
                    behind=0,
                    last_commit=None,
                    last_commit_message=None,
                )
                try:
                    if ref.commit:
                        info.last_commit = datetime.fromtimestamp(
                            ref.commit.committed_date
                        )
                        info.last_commit_message = ref.commit.message.split("\n")[0]
                except (AttributeError, GitCommandError):
                    pass
                branches.append(info)
        except (GitCommandError, ValueError):
            pass

        return ToolResult.ok(branches)

    def _create_branch_info(
        self, branch: Head, current: str, is_remote: bool
    ) -> BranchInfo:
        """Create BranchInfo from a branch reference."""
        upstream = None
        ahead, behind = 0, 0

        try:
            tracking = branch.tracking_branch()
            if tracking:
                upstream = tracking.name
                ahead = sum(1 for _ in self._repo.iter_commits(f"{tracking}..{branch}"))
                behind = sum(
                    1 for _ in self._repo.iter_commits(f"{branch}..{tracking}")
                )
        except (AttributeError, GitCommandError):
            pass

        last_commit = None
        last_commit_message = None
        try:
            commit = branch.commit
            last_commit = datetime.fromtimestamp(commit.committed_date)
            last_commit_message = commit.message.split("\n")[0]
        except (AttributeError, GitCommandError):
            pass

        return BranchInfo(
            name=branch.name,
            is_current=branch.name == current,
            is_remote=is_remote,
            upstream=upstream,
            ahead=ahead,
            behind=behind,
            last_commit=last_commit,
            last_commit_message=last_commit_message,
        )

    def create_branch(
        self, name: str, start_point: Optional[str] = None, checkout: bool = False
    ) -> ToolResult:
        """Create a new branch.

        Args:
            name: Name for the new branch.
            start_point: Commit/branch to start from. Defaults to HEAD.
            checkout: If True, checkout the new branch after creation.

        Returns:
            ToolResult indicating success or failure.
        """
        try:
            if start_point:
                branch = self._repo.create_head(name, start_point)
            else:
                branch = self._repo.create_head(name)

            if checkout:
                branch.checkout()

            return ToolResult.ok({"branch": name, "checked_out": checkout})
        except GitCommandError as e:
            return ToolResult.fail(f"Failed to create branch: {e}")

    def checkout_branch(self, name: str) -> ToolResult:
        """Checkout an existing branch.

        Args:
            name: Name of the branch to checkout.

        Returns:
            ToolResult indicating success or failure.
        """
        try:
            for branch in self._repo.branches:
                if branch.name == name:
                    branch.checkout()
                    return ToolResult.ok({"branch": name})

            if "/" in name:
                self._repo.git.checkout(name)
                return ToolResult.ok({"branch": name})

            return ToolResult.fail(f"Branch not found: {name}")
        except GitCommandError as e:
            return ToolResult.fail(f"Failed to checkout branch: {e}")

    def delete_branch(self, name: str, force: bool = False) -> ToolResult:
        """Delete a branch.

        Args:
            name: Name of the branch to delete.
            force: If True, force delete even if unmerged.

        Returns:
            ToolResult indicating success or failure.
        """
        try:
            for branch in self._repo.branches:
                if branch.name == name:
                    self._repo.delete_head(name, force=force)
                    return ToolResult.ok({"deleted": name})
            return ToolResult.fail(f"Branch not found: {name}")
        except GitCommandError as e:
            return ToolResult.fail(f"Failed to delete branch: {e}")

    def rename_branch(self, old_name: str, new_name: str) -> ToolResult:
        """Rename a branch.

        Args:
            old_name: Current name of the branch.
            new_name: New name for the branch.

        Returns:
            ToolResult indicating success or failure.
        """
        try:
            for branch in self._repo.branches:
                if branch.name == old_name:
                    branch.rename(new_name)
                    return ToolResult.ok({"old_name": old_name, "new_name": new_name})
            return ToolResult.fail(f"Branch not found: {old_name}")
        except GitCommandError as e:
            return ToolResult.fail(f"Failed to rename branch: {e}")

    def get_commits(
        self,
        branch: Optional[str] = None,
        limit: int = 100,
        skip: int = 0,
        paths: Optional[List[str]] = None,
    ) -> ToolResult:
        """Get commit history.

        Args:
            branch: Branch to get commits from. Defaults to current branch.
            limit: Maximum number of commits to return.
            skip: Number of commits to skip.
            paths: Filter commits affecting these paths.

        Returns:
            ToolResult containing list of CommitInfo.
        """
        try:
            if branch:
                ref = branch
            else:
                try:
                    ref = self._repo.active_branch
                except (TypeError, AttributeError):
                    ref = "HEAD"

            commits: List[CommitInfo] = []
            for commit in self._repo.iter_commits(
                ref, max_count=limit, skip=skip, paths=paths
            ):
                info = self._create_commit_info(commit)
                commits.append(info)

            return ToolResult.ok(commits)
        except GitCommandError as e:
            return ToolResult.fail(f"Failed to get commits: {e}")

    def _create_commit_info(self, commit: Commit) -> CommitInfo:
        """Create CommitInfo from a Commit object."""
        branches = []
        tags = []

        for ref in self._repo.references:
            if ref.commit == commit:
                if isinstance(ref, Head):
                    branches.append(ref.name)
                elif isinstance(ref, TagReference):
                    tags.append(ref.name)

        return CommitInfo(
            sha=commit.hexsha,
            short_sha=commit.hexsha[:7],
            message=commit.message,
            author=commit.author.name,
            author_email=commit.author.email,
            date=datetime.fromtimestamp(commit.committed_date),
            parents=[p.hexsha for p in commit.parents],
            branches=branches,
            tags=tags,
        )

    def get_commit_diff(self, commit_sha: str) -> ToolResult:
        """Get the diff for a specific commit.

        Args:
            commit_sha: SHA hash of the commit.

        Returns:
            ToolResult containing list of FileDiff.
        """
        try:
            commit = self._repo.commit(commit_sha)
            diffs: List[FileDiff] = []

            if commit.parents:
                parent = commit.parents[0]
                diff_iter = parent.diff(commit)
            else:
                diff_iter = commit.diff(None, create_patch=True)

            for diff in diff_iter:
                file_diff = self._create_file_diff(diff)
                diffs.append(file_diff)

            return ToolResult.ok(diffs)
        except (GitCommandError, ValueError) as e:
            return ToolResult.fail(f"Failed to get commit diff: {e}")

    def _create_file_diff(self, diff: Diff) -> FileDiff:
        """Create FileDiff from a Diff object."""
        status = self._get_diff_status(diff)

        additions = 0
        deletions = 0
        diff_text = ""

        try:
            if diff.diff:
                diff_text = diff.diff.decode("utf-8", errors="replace")
                for line in diff_text.split("\n"):
                    if line.startswith("+") and not line.startswith("+++"):
                        additions += 1
                    elif line.startswith("-") and not line.startswith("---"):
                        deletions += 1
        except (AttributeError, UnicodeDecodeError):
            pass

        return FileDiff(
            path=diff.b_path or diff.a_path,
            old_path=diff.a_path if diff.renamed_file else None,
            status=status,
            additions=additions,
            deletions=deletions,
            diff_text=diff_text,
        )

    def stage_files(self, paths: List[str]) -> ToolResult:
        """Stage files for commit.

        Args:
            paths: List of file paths to stage.

        Returns:
            ToolResult indicating success or failure.
        """
        try:
            self._repo.index.add(paths)
            return ToolResult.ok({"staged": paths})
        except (GitCommandError, FileNotFoundError) as e:
            return ToolResult.fail(f"Failed to stage files: {e}")

    def unstage_files(self, paths: List[str]) -> ToolResult:
        """Unstage files.

        Args:
            paths: List of file paths to unstage.

        Returns:
            ToolResult indicating success or failure.
        """
        try:
            self._repo.index.reset(paths=paths)
            return ToolResult.ok({"unstaged": paths})
        except GitCommandError as e:
            return ToolResult.fail(f"Failed to unstage files: {e}")

    def commit(
        self,
        message: str,
        author: Optional[Tuple[str, str]] = None,
        allow_empty: bool = False,
    ) -> ToolResult:
        """Create a commit with staged changes.

        Args:
            message: Commit message.
            author: Optional (name, email) tuple for author.
            allow_empty: Allow empty commits.

        Returns:
            ToolResult containing the new commit SHA.
        """
        try:
            if not allow_empty and not self._repo.index.diff("HEAD"):
                return ToolResult.fail("Nothing to commit")

            if author:
                actor = Actor(author[0], author[1])
                commit_obj = self._repo.index.commit(
                    message, author=actor, committer=actor
                )
            else:
                commit_obj = self._repo.index.commit(message)

            return ToolResult.ok(
                {
                    "sha": commit_obj.hexsha,
                    "short_sha": commit_obj.hexsha[:7],
                    "message": message,
                }
            )
        except GitCommandError as e:
            return ToolResult.fail(f"Failed to commit: {e}")

    def amend_commit(self, message: Optional[str] = None) -> ToolResult:
        """Amend the last commit.

        Args:
            message: New commit message. If None, keep original.

        Returns:
            ToolResult containing the amended commit SHA.
        """
        try:
            self._repo.git.commit(
                "--amend", "--no-edit" if message is None else "-m", message or ""
            )
            return ToolResult.ok({"amended": True})
        except GitCommandError as e:
            return ToolResult.fail(f"Failed to amend commit: {e}")

    def revert_commit(self, commit_sha: str, no_commit: bool = False) -> ToolResult:
        """Revert a commit.

        Args:
            commit_sha: SHA of the commit to revert.
            no_commit: If True, stage changes without committing.

        Returns:
            ToolResult indicating success or failure.
        """
        try:
            args = [commit_sha]
            if no_commit:
                args.append("--no-commit")
            self._repo.git.revert(*args)
            return ToolResult.ok({"reverted": commit_sha})
        except GitCommandError as e:
            if "CONFLICT" in str(e):
                return ToolResult.fail(f"Merge conflict during revert: {e}")
            return ToolResult.fail(f"Failed to revert commit: {e}")

    def get_file_diff(self, path: str, staged: bool = False) -> ToolResult:
        """Get diff for a specific file.

        Args:
            path: Path to the file.
            staged: If True, get staged diff.

        Returns:
            ToolResult containing FileDiff.
        """
        try:
            if staged:
                diff_iter = self._repo.index.diff("HEAD", paths=[path])
            else:
                diff_iter = self._repo.index.diff(None, paths=[path])

            for diff in diff_iter:
                file_diff = self._create_file_diff(diff)
                return ToolResult.ok(file_diff)

            return ToolResult.ok(None)
        except GitCommandError as e:
            return ToolResult.fail(f"Failed to get file diff: {e}")

    def discard_changes(self, paths: List[str]) -> ToolResult:
        """Discard local changes to files.

        Args:
            paths: List of file paths to discard changes for.

        Returns:
            ToolResult indicating success or failure.
        """
        try:
            self._repo.git.checkout("--", *paths)
            return ToolResult.ok({"discarded": paths})
        except GitCommandError as e:
            return ToolResult.fail(f"Failed to discard changes: {e}")

    def get_remotes(self) -> ToolResult:
        """Get all remotes.

        Returns:
            ToolResult containing list of RemoteInfo.
        """
        remotes: List[RemoteInfo] = []
        for remote in self._repo.remotes:
            info = RemoteInfo(
                name=remote.name,
                url=remote.url,
                fetch_url=" ".join(remote.urls)
                if hasattr(remote, "urls")
                else remote.url,
                push_url=remote.url,
            )
            remotes.append(info)
        return ToolResult.ok(remotes)

    def add_remote(self, name: str, url: str) -> ToolResult:
        """Add a new remote.

        Args:
            name: Name for the remote.
            url: URL for the remote.

        Returns:
            ToolResult indicating success or failure.
        """
        try:
            self._repo.create_remote(name, url)
            return ToolResult.ok({"name": name, "url": url})
        except GitCommandError as e:
            return ToolResult.fail(f"Failed to add remote: {e}")

    def remove_remote(self, name: str) -> ToolResult:
        """Remove a remote.

        Args:
            name: Name of the remote to remove.

        Returns:
            ToolResult indicating success or failure.
        """
        try:
            self._repo.delete_remote(name)
            return ToolResult.ok({"removed": name})
        except GitCommandError as e:
            return ToolResult.fail(f"Failed to remove remote: {e}")

    def fetch(
        self,
        remote: Optional[str] = None,
        branch: Optional[str] = None,
        prune: bool = True,
    ) -> ToolResult:
        """Fetch from remote.

        Args:
            remote: Remote name. Defaults to all remotes.
            branch: Branch to fetch. Defaults to all branches.
            prune: Prune deleted remote branches.

        Returns:
            ToolResult containing fetch results.
        """
        try:
            kwargs: Dict[str, Any] = {"prune": prune}
            if remote:
                if branch:
                    refspec = f"{branch}:refs/remotes/{remote}/{branch}"
                    self._repo.git.fetch(remote, refspec, **kwargs)
                else:
                    self._repo.git.fetch(remote, **kwargs)
            else:
                for r in self._repo.remotes:
                    r.fetch(prune=prune)
            return ToolResult.ok({"fetched": remote or "all"})
        except GitCommandError as e:
            return ToolResult.fail(f"Failed to fetch: {e}")

    def pull(
        self,
        remote: Optional[str] = None,
        branch: Optional[str] = None,
        rebase: bool = False,
    ) -> ToolResult:
        """Pull from remote.

        Args:
            remote: Remote name.
            branch: Branch to pull.
            rebase: Use rebase instead of merge.

        Returns:
            ToolResult indicating success or failure.
        """
        try:
            kwargs: Dict[str, Any] = {}
            if rebase:
                kwargs["rebase"] = True

            if remote and branch:
                self._repo.git.pull(remote, branch, **kwargs)
            else:
                self._repo.git.pull(**kwargs)

            return ToolResult.ok({"pulled": True})
        except GitCommandError as e:
            if "CONFLICT" in str(e):
                return ToolResult.fail(f"Merge conflict during pull: {e}")
            return ToolResult.fail(f"Failed to pull: {e}")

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
            branch: Branch to push.
            set_upstream: Set upstream for the branch.
            force: Force push.

        Returns:
            ToolResult indicating success or failure.
        """
        try:
            kwargs: Dict[str, Any] = {}
            if set_upstream:
                kwargs["set_upstream"] = True
            if force:
                kwargs["force"] = True

            if remote and branch:
                self._repo.git.push(remote, branch, **kwargs)
            else:
                self._repo.git.push(**kwargs)

            return ToolResult.ok({"pushed": True})
        except GitCommandError as e:
            return ToolResult.fail(f"Failed to push: {e}")

    def merge(
        self, branch: str, no_ff: bool = False, message: Optional[str] = None
    ) -> ToolResult:
        """Merge a branch into the current branch.

        Args:
            branch: Branch to merge.
            no_ff: Create a merge commit even if fast-forward possible.
            message: Custom merge commit message.

        Returns:
            ToolResult indicating success or failure.
        """
        try:
            kwargs: Dict[str, Any] = {}
            if no_ff:
                kwargs["no_ff"] = True
            if message:
                kwargs["m"] = message

            self._repo.git.merge(branch, **kwargs)
            return ToolResult.ok({"merged": branch})
        except GitCommandError as e:
            if "CONFLICT" in str(e):
                return ToolResult.fail(f"Merge conflict: {e}")
            return ToolResult.fail(f"Failed to merge: {e}")

    def abort_merge(self) -> ToolResult:
        """Abort an ongoing merge.

        Returns:
            ToolResult indicating success or failure.
        """
        try:
            self._repo.git.merge("--abort")
            return ToolResult.ok({"aborted": True})
        except GitCommandError as e:
            return ToolResult.fail(f"Failed to abort merge: {e}")

    def rebase(self, onto: str, branch: Optional[str] = None) -> ToolResult:
        """Rebase current or specified branch.

        Args:
            onto: Branch or commit to rebase onto.
            branch: Branch to rebase. Defaults to current branch.

        Returns:
            ToolResult indicating success or failure.
        """
        try:
            args = [onto]
            if branch:
                args.insert(0, branch)
            self._repo.git.rebase(*args)
            return ToolResult.ok({"rebased": True})
        except GitCommandError as e:
            if "CONFLICT" in str(e):
                return ToolResult.fail(f"Rebase conflict: {e}")
            return ToolResult.fail(f"Failed to rebase: {e}")

    def abort_rebase(self) -> ToolResult:
        """Abort an ongoing rebase.

        Returns:
            ToolResult indicating success or failure.
        """
        try:
            self._repo.git.rebase("--abort")
            return ToolResult.ok({"aborted": True})
        except GitCommandError as e:
            return ToolResult.fail(f"Failed to abort rebase: {e}")

    def continue_rebase(self) -> ToolResult:
        """Continue an ongoing rebase after resolving conflicts.

        Returns:
            ToolResult indicating success or failure.
        """
        try:
            self._repo.git.rebase("--continue")
            return ToolResult.ok({"continued": True})
        except GitCommandError as e:
            return ToolResult.fail(f"Failed to continue rebase: {e}")

    def get_stashes(self) -> ToolResult:
        """Get all stashes.

        Returns:
            ToolResult containing list of StashInfo.
        """
        stashes: List[StashInfo] = []
        try:
            stash_list = self._repo.git.stash("list").strip()
            if stash_list:
                for line in stash_list.split("\n"):
                    if not line:
                        continue
                    parts = line.split(":")
                    index = int(parts[0].replace("stash@{", "").replace("}", ""))
                    message = parts[2].strip() if len(parts) > 2 else ""
                    branch = parts[1].strip() if len(parts) > 1 else None
                    stashes.append(
                        StashInfo(
                            index=index,
                            message=message,
                            branch=branch,
                            commit_sha="",
                        )
                    )
        except GitCommandError:
            pass
        return ToolResult.ok(stashes)

    def stash(
        self, message: Optional[str] = None, include_untracked: bool = False
    ) -> ToolResult:
        """Stash current changes.

        Args:
            message: Stash message.
            include_untracked: Include untracked files.

        Returns:
            ToolResult indicating success or failure.
        """
        try:
            args = ["push"]
            if message:
                args.extend(["-m", message])
            if include_untracked:
                args.append("--include-untracked")

            self._repo.git.stash(*args)
            return ToolResult.ok({"stashed": True})
        except GitCommandError as e:
            return ToolResult.fail(f"Failed to stash: {e}")

    def pop_stash(self, index: int = 0) -> ToolResult:
        """Pop a stash from the stash list.

        Args:
            index: Stash index to pop.

        Returns:
            ToolResult indicating success or failure.
        """
        try:
            self._repo.git.stash("pop", f"stash@{{{index}}}")
            return ToolResult.ok({"popped": index})
        except GitCommandError as e:
            if "CONFLICT" in str(e):
                return ToolResult.fail(f"Conflict applying stash: {e}")
            return ToolResult.fail(f"Failed to pop stash: {e}")

    def apply_stash(self, index: int = 0) -> ToolResult:
        """Apply a stash without removing it.

        Args:
            index: Stash index to apply.

        Returns:
            ToolResult indicating success or failure.
        """
        try:
            self._repo.git.stash("apply", f"stash@{{{index}}}")
            return ToolResult.ok({"applied": index})
        except GitCommandError as e:
            if "CONFLICT" in str(e):
                return ToolResult.fail(f"Conflict applying stash: {e}")
            return ToolResult.fail(f"Failed to apply stash: {e}")

    def drop_stash(self, index: int = 0) -> ToolResult:
        """Drop a stash from the stash list.

        Args:
            index: Stash index to drop.

        Returns:
            ToolResult indicating success or failure.
        """
        try:
            self._repo.git.stash("drop", f"stash@{{{index}}}")
            return ToolResult.ok({"dropped": index})
        except GitCommandError as e:
            return ToolResult.fail(f"Failed to drop stash: {e}")

    def get_tags(self) -> ToolResult:
        """Get all tags.

        Returns:
            ToolResult containing list of tag information.
        """
        tags: List[Dict[str, Any]] = []
        for tag in self._repo.tags:
            tag_info: Dict[str, Any] = {
                "name": tag.name,
                "commit": tag.commit.hexsha,
                "message": None,
                "tagger": None,
                "date": None,
            }
            try:
                if hasattr(tag.tag, "message"):
                    tag_info["message"] = tag.tag.message
                if hasattr(tag.tag, "tagger"):
                    tag_info["tagger"] = tag.tag.tagger.name
                    tag_info["date"] = datetime.fromtimestamp(
                        tag.tag.tagged_date
                    ).isoformat()
            except (AttributeError, GitCommandError):
                pass
            tags.append(tag_info)
        return ToolResult.ok(tags)

    def create_tag(
        self, name: str, message: Optional[str] = None, commit: Optional[str] = None
    ) -> ToolResult:
        """Create a new tag.

        Args:
            name: Tag name.
            message: Tag message (creates annotated tag).
            commit: Commit to tag. Defaults to HEAD.

        Returns:
            ToolResult indicating success or failure.
        """
        try:
            if message:
                self._repo.create_tag(name, message=message, ref=commit or "HEAD")
            else:
                self._repo.create_tag(name, ref=commit or "HEAD")
            return ToolResult.ok({"created": name})
        except GitCommandError as e:
            return ToolResult.fail(f"Failed to create tag: {e}")

    def delete_tag(self, name: str) -> ToolResult:
        """Delete a tag.

        Args:
            name: Tag name to delete.

        Returns:
            ToolResult indicating success or failure.
        """
        try:
            self._repo.delete_tag(name)
            return ToolResult.ok({"deleted": name})
        except GitCommandError as e:
            return ToolResult.fail(f"Failed to delete tag: {e}")

    def reset(self, mode: str = "mixed", commit: str = "HEAD") -> ToolResult:
        """Reset the current branch.

        Args:
            mode: Reset mode (soft, mixed, hard).
            commit: Commit to reset to.

        Returns:
            ToolResult indicating success or failure.
        """
        try:
            if mode == "hard":
                self._repo.head.reset(commit, hard=True)
            elif mode == "soft":
                self._repo.head.reset(commit, index=True, working_tree=False)
            else:
                self._repo.head.reset(commit)
            return ToolResult.ok({"reset": commit, "mode": mode})
        except GitCommandError as e:
            return ToolResult.fail(f"Failed to reset: {e}")

    def cherry_pick(self, commit_sha: str, no_commit: bool = False) -> ToolResult:
        """Cherry-pick a commit.

        Args:
            commit_sha: SHA of the commit to cherry-pick.
            no_commit: Stage changes without committing.

        Returns:
            ToolResult indicating success or failure.
        """
        try:
            args = [commit_sha]
            if no_commit:
                args.append("--no-commit")
            self._repo.git.cherry_pick(*args)
            return ToolResult.ok({"cherry_picked": commit_sha})
        except GitCommandError as e:
            if "CONFLICT" in str(e):
                return ToolResult.fail(f"Conflict during cherry-pick: {e}")
            return ToolResult.fail(f"Failed to cherry-pick: {e}")

    def blame(self, path: str) -> ToolResult:
        """Get blame information for a file.

        Args:
            path: Path to the file.

        Returns:
            ToolResult containing blame information.
        """
        try:
            blame_data = []
            for commit, lines in self._repo.blame("HEAD", path):
                blame_data.append(
                    {
                        "commit": commit.hexsha,
                        "author": commit.author.name,
                        "date": datetime.fromtimestamp(
                            commit.committed_date
                        ).isoformat(),
                        "lines": lines,
                    }
                )
            return ToolResult.ok(blame_data)
        except GitCommandError as e:
            return ToolResult.fail(f"Failed to get blame: {e}")

    def log(self, path: Optional[str] = None, limit: int = 100) -> ToolResult:
        """Get commit log, optionally for a specific file.

        Args:
            path: File path to get history for.
            limit: Maximum number of commits.

        Returns:
            ToolResult containing commit log.
        """
        return self.get_commits(paths=[path] if path else None, limit=limit)

    def search_commits(self, query: str, field: str = "message") -> ToolResult:
        """Search commits by message, author, or content.

        Args:
            query: Search query.
            field: Field to search (message, author, content).

        Returns:
            ToolResult containing matching commits.
        """
        try:
            commits: List[CommitInfo] = []
            args = []
            if field == "message":
                args.extend(["--grep", query])
            elif field == "author":
                args.extend(["--author", query])
            elif field == "content":
                args.extend(["-S", query])

            for commit in self._repo.iter_commits(*args):
                info = self._create_commit_info(commit)
                commits.append(info)

            return ToolResult.ok(commits)
        except GitCommandError as e:
            return ToolResult.fail(f"Failed to search commits: {e}")
