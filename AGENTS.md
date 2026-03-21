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
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Dict, List, Optional

from flask import Flask, jsonify
from PySide6.QtWidgets import QMainWindow, QWidget

from gitui.core import GitRepository, ToolResult
```

### Formatting
- Line length: 88 characters (ruff default)
- 4 spaces for indentation
- Double quotes for strings
- Trailing commas in multi-line collections

### Type Annotations
```python
from typing import Optional, List

def get_commits(repo_path: Path, limit: int = 50) -> ToolResult:
    ...

class GitRepository:
    def __init__(self, path: PathLike) -> None:
        self._repo: Optional[Repo] = None
```

- All functions have type hints for parameters and return types
- Use `Optional[T]` for optional parameters
- All methods return `ToolResult` from `gitui.core`

### Naming Conventions
- `snake_case` for functions, methods, variables, modules
- `PascalCase` for classes
- `UPPER_SNAKE_CASE` for constants
- Leading underscore for private: `_private_method`

### ToolResult Pattern
```python
from gitui.core import ToolResult

def some_operation() -> ToolResult:
    try:
        result = do_something()
        return ToolResult.ok(data=result)
    except Exception as e:
        return ToolResult.fail(error=str(e))
```

### Error Handling
```python
class GitUIError(Exception):
    """Base exception for GitUI errors."""
    pass

class RepositoryNotFoundError(GitUIError):
    """Raised when a git repository cannot be found."""
    pass
```

- Use custom exceptions from `gitui.core`
- Always chain exceptions: `raise ... from e`
- Return `ToolResult.fail()` for API-level errors

## Project Structure
```
gitui/
├── __init__.py           # Version and exports
├── __main__.py           # python -m entry
├── cli.py                # CLI with unified flags
├── gui.py                # PySide6 GUI
├── app.py                # Flask web app
├── core.py               # Git operations, ToolResult
├── api.py                # Unified API, OpenAI tools
└── templates/
    └── index.html        # Web interface template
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
- Central widget: sidebar | content | diff view
- Use Qt constants: `Qt.Orientation.Horizontal`, `Qt.ItemDataRole.UserRole`

## OpenAI Function-Calling Tools
```python
from gitui.api import OPENAI_TOOLS, execute_tool_call

# Tools defined for AI assistants
result = execute_tool_call(api, "git_status", {})
result = execute_tool_call(api, "git_commit", {"message": "..."})
```

## Testing Guidelines
```python
@pytest.fixture
def temp_repo(tmp_path: Path) -> Generator[Path, None, None]:
    repo_path = tmp_path / "test_repo"
    repo_path.mkdir()
    subprocess.run(["git", "init"], cwd=repo_path, check=True)
    yield repo_path
```

- Use pytest fixtures for setup
- Mock git operations when appropriate
- Test ToolResult success/failure states

## Pre-commit Checklist
```bash
ruff check . && ruff format --check . && mypy gitui && pytest
```