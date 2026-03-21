# AGENTS.md

Guidelines for AI coding agents working on GitUI - a Python GUI alternative for GitHub Desktop.

## Project Overview

GitUI provides three interfaces for git repository management:
- **CLI**: Command-line interface with unified flags
- **GUI**: PySide6-based graphical interface (default)
- **Web**: Flask-based web interface

## Build/Lint/Test Commands

### Setup
```bash
python -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]"
```

### Running
```bash
gitui                    # Launch GUI (default)
gitui gui                # Explicit GUI mode
gitui web --port 5000    # Web interface
python -m gitui          # Module invocation
```

### Testing
```bash
pytest                                    # Run all tests
pytest tests/test_core.py                 # Single test file
pytest tests/test_core.py::TestToolResult # Single test class
pytest tests/test_core.py::TestToolResult::test_ok_creates_success_result  # Single test
pytest -v                                 # Verbose output
pytest --cov=gitui                        # With coverage
pytest -k "branch"                        # Run tests matching pattern
```

### Linting/Type Checking
```bash
ruff check .                  # Lint
ruff format .                 # Format
ruff format --check .         # Check formatting
mypy gitui                    # Type check
```

## Code Style

### Imports
```python
# Standard library first, third-party second, local last
from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from pathlib import Path
from typing import Any, Dict, Iterator, List, Optional, Tuple

from git import Actor, Commit, Diff, GitCommandError, Repo
from PySide6.QtCore import Qt, QTimer, Signal, Slot
from PySide6.QtWidgets import QMainWindow, QWidget

from gitui.core import GitRepository, ToolResult
from gitui.api import GitUIAPI, OPENAI_TOOLS
```

### Formatting
- Line length: 88 characters (ruff default)
- Target Python version: 3.9+
- 4 spaces for indentation
- Double quotes for strings
- Trailing commas in multi-line collections

### Type Annotations
```python
from typing import Any, Dict, List, Optional, Tuple

def get_commits(self, branch: Optional[str] = None, limit: int = 100,
                skip: int = 0, paths: Optional[List[str]] = None) -> ToolResult:
    ...

class GitRepository:
    def __init__(self, path: PathLike) -> None:
        self.path = Path(path)
        self._repo: Optional[Repo] = None
```

- All functions have type hints for parameters and return types
- Use `Optional[T]` for optional parameters
- All public methods return `ToolResult` from `gitui.core`
- Use `Any` for flexible data structures

### Naming Conventions
- `snake_case` for functions, methods, variables, modules
- `PascalCase` for classes
- `UPPER_SNAKE_CASE` for constants
- Leading underscore for private: `_private_method`, `_repo`
- Trailing underscore for type conflicts: `commit_` (if `commit` is a method)

### Dataclasses
```python
from dataclasses import dataclass, field
from typing import Any, Dict, Optional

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
```

All dataclasses should have a `to_dict()` method for JSON serialization.

### ToolResult Pattern
```python
from gitui.core import ToolResult

def some_operation(self) -> ToolResult:
    try:
        result = self._do_something()
        return ToolResult.ok(data=result)
    except GitCommandError as e:
        return ToolResult.fail(f"Failed to do something: {e}")

# Usage:
result = repo.get_status()
if result.success:
    status = result.data  # StatusInfo instance
else:
    error = result.error  # Error message string
```

### Error Handling
```python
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
```

- Use custom exceptions from `gitui.core`
- Always chain exceptions: `raise RepositoryNotFoundError(...) from e`
- Return `ToolResult.fail()` for API-level errors with descriptive messages
- Handle `GitCommandError` from GitPython explicitly

### Docstrings
```python
def create_branch(self, name: str, start_point: Optional[str] = None,
                  checkout: bool = False) -> ToolResult:
    """Create a new branch.

    Args:
        name: Name for the new branch.
        start_point: Commit/branch to start from. Defaults to HEAD.
        checkout: If True, checkout the new branch after creation.

    Returns:
        ToolResult indicating success or failure.
    """
```

Use Google-style docstrings with Args and Returns sections.

## Project Structure
```
gitui/
├── __init__.py           # Version and exports
├── __main__.py           # python -m entry
├── cli.py                # CLI with unified flags (click)
├── gui.py                # PySide6 GUI
├── app.py                # Flask web app
├── core.py               # Git operations, ToolResult, dataclasses
├── api.py                # Unified API, OpenAI tools
└── templates/
    └── index.html        # Web interface template

tests/
├── conftest.py           # Pytest fixtures
├── test_core.py          # Core module tests
├── test_api.py           # API tests
└── test_cli.py           # CLI tests
```

## CLI Unified Flags
All CLI commands support:
- `-V, --version`: Show version
- `-v, --verbose`: Verbose output
- `-o, --output`: Output file path
- `--json`: JSON output format
- `-q, --quiet`: Suppress output
- `-C, --directory`: Repository directory

## GUI Guidelines
- Use default PySide6 styling (no custom colors/fonts)
- Layout: sidebar | content | diff view
- Use Qt constants: `Qt.Orientation.Horizontal`, `Qt.ItemDataRole.UserRole`
- Use signals/slots for event handling: `status_changed = Signal()`
- QTimer for periodic refresh: `QTimer.timeout.connect(self._refresh_status)`

## OpenAI Function-Calling Tools
```python
from gitui.api import OPENAI_TOOLS, execute_tool_call

# Tools defined for AI assistants
result = execute_tool_call(api, "git_status", {})
result = execute_tool_call(api, "git_commit", {"message": "..."})
result = execute_tool_call(api, "git_branch_create", {"name": "feature", "checkout": True})
```

## Testing Guidelines
```python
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
    # Create initial commit
    test_file = repo_path / "test.txt"
    test_file.write_text("Hello, World!")
    subprocess.run(["git", "add", "test.txt"], cwd=repo_path, check=True)
    subprocess.run(["git", "commit", "-m", "Initial commit"], cwd=repo_path, check=True)
    yield repo_path

@pytest.fixture
def repo(temp_repo: Path) -> GitRepository:
    """Create a GitRepository instance with a temporary repository."""
    return GitRepository(temp_repo)
```

- Use pytest fixtures for setup (defined in `tests/conftest.py`)
- Fixtures: `temp_repo`, `repo`, `api`
- Test ToolResult success/failure states
- Use `capture_output=True` for subprocess calls in fixtures

## Pre-commit Checklist
```bash
ruff check . && ruff format --check . && mypy gitui && pytest
```

## Key Dependencies
- `PySide6>=6.5.0` - GUI framework
- `flask>=2.3.0` - Web framework
- `gitpython>=3.1.0` - Git operations
- `click>=8.1.0` - CLI framework
- `rich>=13.0.0` - CLI output formatting