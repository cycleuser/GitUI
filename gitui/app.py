"""GitUI Web Application Module - Flask-based web interface.

This module provides a web interface for GitUI with:
- REST API for all git operations
- Web UI for repository management
- WebSocket support for real-time updates
"""

import json
import os
from pathlib import Path
from typing import Any, Dict, Optional

from flask import Flask, jsonify, render_template, request, send_from_directory

from gitui import __version__
from gitui.api import GitUIAPI, ToolResult


app = Flask(__name__)
app.config["SECRET_KEY"] = os.environ.get("GITUI_SECRET_KEY", "gitui-dev-key")

_api: Optional[GitUIAPI] = None


def get_api() -> GitUIAPI:
    """Get or create the API instance."""
    global _api
    if _api is None:
        _api = GitUIAPI()
    return _api


def result_to_response(result: ToolResult) -> Dict[str, Any]:
    """Convert ToolResult to JSON response."""
    return result.to_dict()


@app.route("/")
def index() -> str:
    """Render the main page."""
    return render_template("index.html", version=__version__)


@app.route("/api/status", methods=["GET"])
def api_status() -> Dict[str, Any]:
    """Get repository status."""
    repo_path = request.args.get("path", ".")
    api = get_api()
    api.open_repository(Path(repo_path))
    result = api.get_status()
    return result_to_response(result)


@app.route("/api/branches", methods=["GET"])
def api_branches() -> Dict[str, Any]:
    """Get all branches."""
    result = get_api().get_branches()
    return result_to_response(result)


@app.route("/api/branches", methods=["POST"])
def api_create_branch() -> Dict[str, Any]:
    """Create a new branch."""
    data = request.json or {}
    result = get_api().create_branch(
        data.get("name", ""),
        data.get("start_point"),
        data.get("checkout", False),
    )
    return result_to_response(result)


@app.route("/api/branches/<name>/checkout", methods=["POST"])
def api_checkout_branch(name: str) -> Dict[str, Any]:
    """Checkout a branch."""
    result = get_api().checkout_branch(name)
    return result_to_response(result)


@app.route("/api/branches/<name>", methods=["DELETE"])
def api_delete_branch(name: str) -> Dict[str, Any]:
    """Delete a branch."""
    data = request.json or {}
    result = get_api().delete_branch(name, data.get("force", False))
    return result_to_response(result)


@app.route("/api/commits", methods=["GET"])
def api_commits() -> Dict[str, Any]:
    """Get commit history."""
    branch = request.args.get("branch")
    limit = int(request.args.get("limit", 100))
    result = get_api().get_commits(branch, limit)
    return result_to_response(result)


@app.route("/api/commits/<sha>/diff", methods=["GET"])
def api_commit_diff(sha: str) -> Dict[str, Any]:
    """Get diff for a commit."""
    result = get_api().get_commit_diff(sha)
    return result_to_response(result)


@app.route("/api/stage", methods=["POST"])
def api_stage() -> Dict[str, Any]:
    """Stage files."""
    data = request.json or {}
    result = get_api().stage_files(data.get("paths", []))
    return result_to_response(result)


@app.route("/api/unstage", methods=["POST"])
def api_unstage() -> Dict[str, Any]:
    """Unstage files."""
    data = request.json or {}
    result = get_api().unstage_files(data.get("paths", []))
    return result_to_response(result)


@app.route("/api/commit", methods=["POST"])
def api_commit() -> Dict[str, Any]:
    """Create a commit."""
    data = request.json or {}
    result = get_api().commit(
        data.get("message", ""),
        data.get("author"),
        data.get("allow_empty", False),
    )
    return result_to_response(result)


@app.route("/api/amend", methods=["POST"])
def api_amend() -> Dict[str, Any]:
    """Amend the last commit."""
    data = request.json or {}
    result = get_api().amend_commit(data.get("message"))
    return result_to_response(result)


@app.route("/api/revert/<sha>", methods=["POST"])
def api_revert(sha: str) -> Dict[str, Any]:
    """Revert a commit."""
    data = request.json or {}
    result = get_api().revert_commit(sha, data.get("no_commit", False))
    return result_to_response(result)


@app.route("/api/diff", methods=["GET"])
def api_diff() -> Dict[str, Any]:
    """Get diff for a file."""
    path = request.args.get("path", "")
    staged = request.args.get("staged", "false").lower() == "true"
    result = get_api().get_file_diff(path, staged)
    return result_to_response(result)


@app.route("/api/discard", methods=["POST"])
def api_discard() -> Dict[str, Any]:
    """Discard changes."""
    data = request.json or {}
    result = get_api().discard_changes(data.get("paths", []))
    return result_to_response(result)


@app.route("/api/remotes", methods=["GET"])
def api_remotes() -> Dict[str, Any]:
    """Get all remotes."""
    result = get_api().get_remotes()
    return result_to_response(result)


@app.route("/api/remotes", methods=["POST"])
def api_add_remote() -> Dict[str, Any]:
    """Add a remote."""
    data = request.json or {}
    result = get_api().add_remote(data.get("name", ""), data.get("url", ""))
    return result_to_response(result)


@app.route("/api/remotes/<name>", methods=["DELETE"])
def api_remove_remote(name: str) -> Dict[str, Any]:
    """Remove a remote."""
    result = get_api().remove_remote(name)
    return result_to_response(result)


@app.route("/api/fetch", methods=["POST"])
def api_fetch() -> Dict[str, Any]:
    """Fetch from remote."""
    data = request.json or {}
    result = get_api().fetch(
        data.get("remote"),
        data.get("branch"),
        data.get("prune", True),
    )
    return result_to_response(result)


@app.route("/api/pull", methods=["POST"])
def api_pull() -> Dict[str, Any]:
    """Pull from remote."""
    data = request.json or {}
    result = get_api().pull(
        data.get("remote"),
        data.get("branch"),
        data.get("rebase", False),
    )
    return result_to_response(result)


@app.route("/api/push", methods=["POST"])
def api_push() -> Dict[str, Any]:
    """Push to remote."""
    data = request.json or {}
    result = get_api().push(
        data.get("remote"),
        data.get("branch"),
        data.get("set_upstream", False),
        data.get("force", False),
    )
    return result_to_response(result)


@app.route("/api/merge", methods=["POST"])
def api_merge() -> Dict[str, Any]:
    """Merge a branch."""
    data = request.json or {}
    result = get_api().merge(
        data.get("branch", ""),
        data.get("no_ff", False),
        data.get("message"),
    )
    return result_to_response(result)


@app.route("/api/merge/abort", methods=["POST"])
def api_abort_merge() -> Dict[str, Any]:
    """Abort merge."""
    result = get_api().abort_merge()
    return result_to_response(result)


@app.route("/api/rebase", methods=["POST"])
def api_rebase() -> Dict[str, Any]:
    """Rebase."""
    data = request.json or {}
    result = get_api().rebase(data.get("onto", ""), data.get("branch"))
    return result_to_response(result)


@app.route("/api/rebase/abort", methods=["POST"])
def api_abort_rebase() -> Dict[str, Any]:
    """Abort rebase."""
    result = get_api().abort_rebase()
    return result_to_response(result)


@app.route("/api/rebase/continue", methods=["POST"])
def api_continue_rebase() -> Dict[str, Any]:
    """Continue rebase."""
    result = get_api().continue_rebase()
    return result_to_response(result)


@app.route("/api/stashes", methods=["GET"])
def api_stashes() -> Dict[str, Any]:
    """Get all stashes."""
    result = get_api().get_stashes()
    return result_to_response(result)


@app.route("/api/stash", methods=["POST"])
def api_stash() -> Dict[str, Any]:
    """Stash changes."""
    data = request.json or {}
    result = get_api().stash(data.get("message"), data.get("include_untracked", False))
    return result_to_response(result)


@app.route("/api/stash/pop", methods=["POST"])
def api_pop_stash() -> Dict[str, Any]:
    """Pop stash."""
    data = request.json or {}
    result = get_api().pop_stash(data.get("index", 0))
    return result_to_response(result)


@app.route("/api/stash/apply", methods=["POST"])
def api_apply_stash() -> Dict[str, Any]:
    """Apply stash."""
    data = request.json or {}
    result = get_api().apply_stash(data.get("index", 0))
    return result_to_response(result)


@app.route("/api/stash/drop", methods=["POST"])
def api_drop_stash() -> Dict[str, Any]:
    """Drop stash."""
    data = request.json or {}
    result = get_api().drop_stash(data.get("index", 0))
    return result_to_response(result)


@app.route("/api/tags", methods=["GET"])
def api_tags() -> Dict[str, Any]:
    """Get all tags."""
    result = get_api().get_tags()
    return result_to_response(result)


@app.route("/api/tags", methods=["POST"])
def api_create_tag() -> Dict[str, Any]:
    """Create a tag."""
    data = request.json or {}
    result = get_api().create_tag(
        data.get("name", ""),
        data.get("message"),
        data.get("commit"),
    )
    return result_to_response(result)


@app.route("/api/tags/<name>", methods=["DELETE"])
def api_delete_tag(name: str) -> Dict[str, Any]:
    """Delete a tag."""
    result = get_api().delete_tag(name)
    return result_to_response(result)


@app.route("/api/reset", methods=["POST"])
def api_reset() -> Dict[str, Any]:
    """Reset."""
    data = request.json or {}
    result = get_api().reset(data.get("mode", "mixed"), data.get("commit", "HEAD"))
    return result_to_response(result)


@app.route("/api/cherry-pick", methods=["POST"])
def api_cherry_pick() -> Dict[str, Any]:
    """Cherry-pick."""
    data = request.json or {}
    result = get_api().cherry_pick(data.get("commit", ""), data.get("no_commit", False))
    return result_to_response(result)


@app.route("/api/blame", methods=["GET"])
def api_blame() -> Dict[str, Any]:
    """Get blame for a file."""
    path = request.args.get("path", "")
    result = get_api().blame(path)
    return result_to_response(result)


@app.route("/api/clone", methods=["POST"])
def api_clone() -> Dict[str, Any]:
    """Clone a repository."""
    data = request.json or {}
    result = GitUIAPI.clone(data.get("url", ""), data.get("path", ""))
    return result_to_response(result)


@app.route("/api/init", methods=["POST"])
def api_init() -> Dict[str, Any]:
    """Initialize a repository."""
    data = request.json or {}
    result = GitUIAPI.init(data.get("path", ""), data.get("bare", False))
    return result_to_response(result)


@app.route("/api/open", methods=["POST"])
def api_open() -> Dict[str, Any]:
    """Open a repository."""
    data = request.json or {}
    result = get_api().open_repository(Path(data.get("path", ".")))
    return result_to_response(result)


@app.route("/api/search", methods=["GET"])
def api_search() -> Dict[str, Any]:
    """Search commits."""
    query = request.args.get("q", "")
    field = request.args.get("field", "message")
    result = get_api().search_commits(query, field)
    return result_to_response(result)


@app.route("/api/log", methods=["GET"])
def api_log() -> Dict[str, Any]:
    """Get log."""
    path = request.args.get("path")
    limit = int(request.args.get("limit", 100))
    result = get_api().log(path, limit)
    return result_to_response(result)


def run_server(host: str = "127.0.0.1", port: int = 5000, debug: bool = False) -> None:
    """Run the Flask development server.

    Args:
        host: Host to bind to.
        port: Port to listen on.
        debug: Enable debug mode.
    """
    app.run(host=host, port=port, debug=debug)


if __name__ == "__main__":
    run_server()