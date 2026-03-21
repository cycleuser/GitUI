"""GitUI - A powerful GUI alternative for GitHub Desktop.

GitUI provides a comprehensive interface for managing git repositories
with CLI, GUI (PySide6), and Web (Flask) interfaces.

Example usage:
    # CLI
    gitui status
    gitui commit -m "message"

    # GUI
    gitui gui

    # Web
    gitui web --port 5000
"""

__version__ = "1.0.0"
__author__ = "cycleuser"
__license__ = "GPL-3.0"

from gitui.api import OPENAI_TOOLS, GitUIAPI, ToolResult, execute_tool_call
from gitui.core import (
    BranchInfo,
    CommitInfo,
    FileDiff,
    FileStatus,
    GitOperationError,
    GitRepository,
    GitUIError,
    MergeConflictError,
    RemoteInfo,
    RepositoryNotFoundError,
    StashInfo,
    StatusInfo,
)

__all__ = [
    "__version__",
    "__author__",
    "__license__",
    "GitUIAPI",
    "ToolResult",
    "execute_tool_call",
    "OPENAI_TOOLS",
    "GitRepository",
    "GitUIError",
    "RepositoryNotFoundError",
    "GitOperationError",
    "MergeConflictError",
    "FileStatus",
    "BranchInfo",
    "CommitInfo",
    "FileDiff",
    "StashInfo",
    "RemoteInfo",
    "StatusInfo",
]
