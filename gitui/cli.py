"""GitUI CLI Module - Command-line interface with unified flags.

This module provides a comprehensive CLI for GitUI with unified flags:
- -V, --version: Show version
- -v, --verbose: Verbose output
- -o, --output: Output file path
- --json: JSON output format
- -q, --quiet: Suppress output

Commands follow GitHub Desktop functionality with git operations.
"""

import json
from pathlib import Path
from typing import Any, Dict, List, Optional

import click
from rich.console import Console
from rich.syntax import Syntax
from rich.table import Table

from gitui import __version__
from gitui.api import GitUIAPI, ToolResult

console = Console()


def output_result(
    result: ToolResult,
    json_output: bool = False,
    output_file: Optional[str] = None,
    quiet: bool = False,
) -> None:
    """Format and output a ToolResult.

    Args:
        result: ToolResult to output.
        json_output: Output as JSON.
        output_file: Write to file instead of stdout.
        quiet: Suppress output.
    """
    if quiet:
        return

    if json_output:
        output = json.dumps(result.to_dict(), indent=2, default=str)
    else:
        if result.success:
            output = (
                json.dumps(result.data, indent=2, default=str)
                if result.data
                else "Success"
            )
        else:
            output = f"Error: {result.error}"

    if output_file:
        Path(output_file).write_text(output)
    else:
        console.print(output)


def print_table(
    data: List[Dict[str, Any]], columns: List[str], headers: Optional[List[str]] = None
) -> None:
    """Print data as a table.

    Args:
        data: List of dictionaries.
        columns: Column keys to display.
        headers: Optional custom headers.
    """
    table = Table(show_header=True, header_style="bold")
    display_headers = headers or columns

    for header in display_headers:
        table.add_column(header)

    for row in data:
        table.add_row(*[str(row.get(col, "")) for col in columns])

    console.print(table)


@click.group(invoke_without_command=True)
@click.option("-V", "--version", is_flag=True, help="Show version and exit")
@click.option("-v", "--verbose", is_flag=True, help="Verbose output")
@click.option("-o", "--output", type=click.Path(), help="Output file path")
@click.option("--json", "json_output", is_flag=True, help="Output as JSON")
@click.option("-q", "--quiet", is_flag=True, help="Suppress output")
@click.option(
    "-C",
    "--directory",
    type=click.Path(exists=True),
    default=".",
    help="Repository directory",
)
@click.pass_context
def main(
    ctx: click.Context,
    version: bool,
    verbose: bool,
    output: Optional[str],
    json_output: bool,
    quiet: bool,
    directory: str,
) -> None:
    """GitUI - A powerful GUI alternative for GitHub Desktop.

    Manage git repositories with a simple CLI, GUI, or Web interface.
    Run without arguments to launch GUI.
    """
    if version:
        console.print(f"gitui version {__version__}")
        return

    ctx.ensure_object(dict)
    ctx.obj["verbose"] = verbose
    ctx.obj["output"] = output
    ctx.obj["json_output"] = json_output
    ctx.obj["quiet"] = quiet
    ctx.obj["directory"] = Path(directory).resolve()

    if ctx.invoked_subcommand is None:
        from gitui.gui import main as gui_main

        ctx.invoke(gui_main)


@main.command()
@click.pass_context
def gui(ctx: click.Context) -> None:
    """Launch the graphical user interface."""
    from gitui.gui import run_gui

    run_gui(ctx.obj["directory"])


@main.command()
@click.option("--host", default="127.0.0.1", help="Host to bind to")
@click.option("--port", default=5000, help="Port to listen on")
@click.option("--debug", is_flag=True, help="Enable debug mode")
@click.pass_context
def web(ctx: click.Context, host: str, port: int, debug: bool) -> None:
    """Launch the web interface."""
    from gitui.app import run_server

    console.print(f"Starting GitUI web server at http://{host}:{port}")
    run_server(host=host, port=port, debug=debug)


@main.command()
@click.argument("url")
@click.argument("path", type=click.Path())
@click.pass_context
def clone(ctx: click.Context, url: str, path: str) -> None:
    """Clone a repository.

    Usage: gitui clone <url> <path>
    """
    result = GitUIAPI.clone(url, path)
    output_result(result, ctx.obj["json_output"], ctx.obj["output"], ctx.obj["quiet"])


@main.command()
@click.argument("path", type=click.Path(), default=".")
@click.option("--bare", is_flag=True, help="Create a bare repository")
@click.pass_context
def init(ctx: click.Context, path: str, bare: bool) -> None:
    """Initialize a new git repository.

    Usage: gitui init [path]
    """
    result = GitUIAPI.init(path, bare)
    output_result(result, ctx.obj["json_output"], ctx.obj["output"], ctx.obj["quiet"])


@main.command()
@click.pass_context
def status(ctx: click.Context) -> None:
    """Show repository status.

    Usage: gitui status
    """
    api = GitUIAPI(ctx.obj["directory"])
    result = api.get_status()

    if ctx.obj["json_output"]:
        output_result(
            result, ctx.obj["json_output"], ctx.obj["output"], ctx.obj["quiet"]
        )
        return

    if not result.success:
        console.print(f"[red]Error: {result.error}[/red]")
        return

    data = result.data
    console.print(f"On branch [bold]{data.branch}[/bold]")

    if data.is_clean:
        console.print("[green]Working tree clean[/green]")
        return

    if data.staged_files:
        console.print("\n[bold]Changes to be committed:[/bold]")
        for path, status in data.staged_files:
            console.print(f"  [green]{status.value}[/green]\t{path}")

    if data.unstaged_files:
        console.print("\n[bold]Changes not staged for commit:[/bold]")
        for path, status in data.unstaged_files:
            console.print(f"  [red]{status.value}[/red]\t{path}")

    if data.untracked_files:
        console.print("\n[bold]Untracked files:[/bold]")
        for path in data.untracked_files:
            console.print(f"  [yellow]?[/yellow]\t{path}")

    if data.ahead or data.behind:
        console.print(
            f"\nYour branch is ahead by {data.ahead} and behind by {data.behind} commits."
        )


@main.command("branch")
@click.argument("name", required=False)
@click.option("-c", "--create", is_flag=True, help="Create a new branch")
@click.option("-d", "--delete", is_flag=True, help="Delete a branch")
@click.option("-r", "--remote", is_flag=True, help="List remote branches")
@click.option("-a", "--all", "all_branches", is_flag=True, help="List all branches")
@click.pass_context
def branch_cmd(
    ctx: click.Context,
    name: Optional[str],
    create: bool,
    delete: bool,
    remote: bool,
    all_branches: bool,
) -> None:
    """List, create, or delete branches.

    Usage: gitui branch [name] [--create | --delete]
    """
    api = GitUIAPI(ctx.obj["directory"])

    if create and name:
        result = api.create_branch(name)
        output_result(
            result, ctx.obj["json_output"], ctx.obj["output"], ctx.obj["quiet"]
        )
        return

    if delete and name:
        result = api.delete_branch(name)
        output_result(
            result, ctx.obj["json_output"], ctx.obj["output"], ctx.obj["quiet"]
        )
        return

    result = api.get_branches()
    if not result.success:
        console.print(f"[red]Error: {result.error}[/red]")
        return

    branches = result.data
    if ctx.obj["json_output"]:
        output_result(
            result, ctx.obj["json_output"], ctx.obj["output"], ctx.obj["quiet"]
        )
        return

    table = Table(show_header=True, header_style="bold")
    table.add_column("Branch")
    table.add_column("Status")
    table.add_column("Upstream")
    table.add_column("Ahead/Behind")

    for b in branches:
        if remote and not b.is_remote:
            continue
        if not all_branches and not remote and b.is_remote:
            continue

        status = "* " if b.is_current else "  "
        upstream = b.upstream or "-"
        ahead_behind = f"↑{b.ahead} ↓{b.behind}" if b.ahead or b.behind else "-"
        table.add_row(
            status + b.name,
            "remote" if b.is_remote else "local",
            upstream,
            ahead_behind,
        )

    console.print(table)


@main.command()
@click.argument("branch", required=False)
@click.option("-b", "--create", "create_branch", help="Create and checkout new branch")
@click.pass_context
def checkout(
    ctx: click.Context, branch: Optional[str], create_branch: Optional[str]
) -> None:
    """Switch branches.

    Usage: gitui checkout <branch>
           gitui checkout -b <new-branch>
    """
    api = GitUIAPI(ctx.obj["directory"])

    if create_branch:
        result = api.create_branch(create_branch, checkout=True)
    elif branch:
        result = api.checkout_branch(branch)
    else:
        console.print("[red]Error: branch name required[/red]")
        return

    output_result(result, ctx.obj["json_output"], ctx.obj["output"], ctx.obj["quiet"])


@main.command()
@click.option("-n", "--limit", default=20, help="Number of commits to show")
@click.option("--oneline", is_flag=True, help="One line per commit")
@click.argument("branch", required=False)
@click.pass_context
def log(ctx: click.Context, limit: int, oneline: bool, branch: Optional[str]) -> None:
    """Show commit history.

    Usage: gitui log [branch] [--limit N]
    """
    api = GitUIAPI(ctx.obj["directory"])
    result = api.get_commits(branch, limit)

    if not result.success:
        console.print(f"[red]Error: {result.error}[/red]")
        return

    if ctx.obj["json_output"]:
        output_result(
            result, ctx.obj["json_output"], ctx.obj["output"], ctx.obj["quiet"]
        )
        return

    for commit in result.data:
        if oneline:
            console.print(
                f"[yellow]{commit.short_sha}[/yellow] {commit.message.split(chr(10))[0]}"
            )
        else:
            console.print(f"[yellow]commit {commit.sha}[/yellow]")
            console.print(f"Author: {commit.author} <{commit.author_email}>")
            console.print(f"Date:   {commit.date}")
            console.print()
            console.print(f"    {commit.message.split(chr(10))[0]}")
            console.print()


@main.command()
@click.argument("paths", nargs=-1, type=click.Path())
@click.pass_context
def add(ctx: click.Context, paths: List[str]) -> None:
    """Stage files for commit.

    Usage: gitui add <paths...>
    """
    api = GitUIAPI(ctx.obj["directory"])
    result = api.stage_files(list(paths))
    output_result(result, ctx.obj["json_output"], ctx.obj["output"], ctx.obj["quiet"])


@main.command()
@click.argument("paths", nargs=-1, type=click.Path())
@click.pass_context
def reset(ctx: click.Context, paths: List[str]) -> None:
    """Unstage files.

    Usage: gitui reset <paths...>
    """
    api = GitUIAPI(ctx.obj["directory"])
    result = api.unstage_files(list(paths))
    output_result(result, ctx.obj["json_output"], ctx.obj["output"], ctx.obj["quiet"])


@main.command()
@click.option("-m", "--message", required=True, help="Commit message")
@click.option("--allow-empty", is_flag=True, help="Allow empty commit")
@click.pass_context
def commit(ctx: click.Context, message: str, allow_empty: bool) -> None:
    """Create a commit.

    Usage: gitui commit -m "message"
    """
    api = GitUIAPI(ctx.obj["directory"])
    result = api.commit(message, allow_empty=allow_empty)
    output_result(result, ctx.obj["json_output"], ctx.obj["output"], ctx.obj["quiet"])


@main.command()
@click.argument("remote", required=False)
@click.argument("branch", required=False)
@click.option("--rebase", is_flag=True, help="Rebase instead of merge")
@click.pass_context
def pull(
    ctx: click.Context, remote: Optional[str], branch: Optional[str], rebase: bool
) -> None:
    """Pull from remote.

    Usage: gitui pull [remote [branch]]
    """
    api = GitUIAPI(ctx.obj["directory"])
    result = api.pull(remote, branch, rebase)
    output_result(result, ctx.obj["json_output"], ctx.obj["output"], ctx.obj["quiet"])


@main.command()
@click.argument("remote", required=False)
@click.argument("branch", required=False)
@click.option("-u", "--set-upstream", is_flag=True, help="Set upstream")
@click.option("-f", "--force", is_flag=True, help="Force push")
@click.pass_context
def push(
    ctx: click.Context,
    remote: Optional[str],
    branch: Optional[str],
    set_upstream: bool,
    force: bool,
) -> None:
    """Push to remote.

    Usage: gitui push [remote [branch]]
    """
    api = GitUIAPI(ctx.obj["directory"])
    result = api.push(remote, branch, set_upstream, force)
    output_result(result, ctx.obj["json_output"], ctx.obj["output"], ctx.obj["quiet"])


@main.command()
@click.argument("remote", required=False)
@click.option("--prune", is_flag=True, default=True, help="Prune deleted branches")
@click.pass_context
def fetch(ctx: click.Context, remote: Optional[str], prune: bool) -> None:
    """Fetch from remote.

    Usage: gitui fetch [remote]
    """
    api = GitUIAPI(ctx.obj["directory"])
    result = api.fetch(remote, prune=prune)
    output_result(result, ctx.obj["json_output"], ctx.obj["output"], ctx.obj["quiet"])


@main.command()
@click.argument("branch")
@click.option("--no-ff", is_flag=True, help="Create a merge commit")
@click.option("-m", "--message", help="Merge commit message")
@click.pass_context
def merge(ctx: click.Context, branch: str, no_ff: bool, message: Optional[str]) -> None:
    """Merge a branch.

    Usage: gitui merge <branch>
    """
    api = GitUIAPI(ctx.obj["directory"])
    result = api.merge(branch, no_ff, message)
    output_result(result, ctx.obj["json_output"], ctx.obj["output"], ctx.obj["quiet"])


@main.command()
@click.argument("onto")
@click.argument("branch", required=False)
@click.pass_context
def rebase(ctx: click.Context, onto: str, branch: Optional[str]) -> None:
    """Rebase current branch.

    Usage: gitui rebase <onto> [branch]
    """
    api = GitUIAPI(ctx.obj["directory"])
    result = api.rebase(onto, branch)
    output_result(result, ctx.obj["json_output"], ctx.obj["output"], ctx.obj["quiet"])


@main.command()
@click.pass_context
def remotes(ctx: click.Context) -> None:
    """List remotes.

    Usage: gitui remotes
    """
    api = GitUIAPI(ctx.obj["directory"])
    result = api.get_remotes()

    if not result.success:
        console.print(f"[red]Error: {result.error}[/red]")
        return

    if ctx.obj["json_output"]:
        output_result(
            result, ctx.obj["json_output"], ctx.obj["output"], ctx.obj["quiet"]
        )
        return

    table = Table(show_header=True, header_style="bold")
    table.add_column("Name")
    table.add_column("URL")

    for r in result.data:
        table.add_row(r.name, r.url)

    console.print(table)


@main.command("remote-add")
@click.argument("name")
@click.argument("url")
@click.pass_context
def remote_add(ctx: click.Context, name: str, url: str) -> None:
    """Add a remote.

    Usage: gitui remote-add <name> <url>
    """
    api = GitUIAPI(ctx.obj["directory"])
    result = api.add_remote(name, url)
    output_result(result, ctx.obj["json_output"], ctx.obj["output"], ctx.obj["quiet"])


@main.command("remote-remove")
@click.argument("name")
@click.pass_context
def remote_remove(ctx: click.Context, name: str) -> None:
    """Remove a remote.

    Usage: gitui remote-remove <name>
    """
    api = GitUIAPI(ctx.obj["directory"])
    result = api.remove_remote(name)
    output_result(result, ctx.obj["json_output"], ctx.obj["output"], ctx.obj["quiet"])


@main.command()
@click.option("-m", "--message", help="Stash message")
@click.option("-u", "--include-untracked", is_flag=True, help="Include untracked files")
@click.pass_context
def stash(ctx: click.Context, message: Optional[str], include_untracked: bool) -> None:
    """Stash current changes.

    Usage: gitui stash [-m "message"]
    """
    api = GitUIAPI(ctx.obj["directory"])
    result = api.stash(message, include_untracked)
    output_result(result, ctx.obj["json_output"], ctx.obj["output"], ctx.obj["quiet"])


@main.command("stash-pop")
@click.argument("index", type=int, default=0)
@click.pass_context
def stash_pop(ctx: click.Context, index: int) -> None:
    """Pop a stash.

    Usage: gitui stash-pop [index]
    """
    api = GitUIAPI(ctx.obj["directory"])
    result = api.pop_stash(index)
    output_result(result, ctx.obj["json_output"], ctx.obj["output"], ctx.obj["quiet"])


@main.command("stash-list")
@click.pass_context
def stash_list(ctx: click.Context) -> None:
    """List stashes.

    Usage: gitui stash-list
    """
    api = GitUIAPI(ctx.obj["directory"])
    result = api.get_stashes()

    if not result.success:
        console.print(f"[red]Error: {result.error}[/red]")
        return

    if ctx.obj["json_output"]:
        output_result(
            result, ctx.obj["json_output"], ctx.obj["output"], ctx.obj["quiet"]
        )
        return

    for s in result.data:
        console.print(f"stash@{{{s.index}}}: {s.message}")


@main.command()
@click.pass_context
def tags(ctx: click.Context) -> None:
    """List tags.

    Usage: gitui tags
    """
    api = GitUIAPI(ctx.obj["directory"])
    result = api.get_tags()

    if not result.success:
        console.print(f"[red]Error: {result.error}[/red]")
        return

    if ctx.obj["json_output"]:
        output_result(
            result, ctx.obj["json_output"], ctx.obj["output"], ctx.obj["quiet"]
        )
        return

    for t in result.data:
        console.print(t["name"])


@main.command("tag-create")
@click.argument("name")
@click.option("-m", "--message", help="Tag message (annotated tag)")
@click.option("-c", "--commit", "commit_ref", help="Commit to tag")
@click.pass_context
def tag_create(
    ctx: click.Context, name: str, message: Optional[str], commit_ref: Optional[str]
) -> None:
    """Create a tag.

    Usage: gitui tag-create <name> [-m "message"]
    """
    api = GitUIAPI(ctx.obj["directory"])
    result = api.create_tag(name, message, commit_ref)
    output_result(result, ctx.obj["json_output"], ctx.obj["output"], ctx.obj["quiet"])


@main.command("tag-delete")
@click.argument("name")
@click.pass_context
def tag_delete(ctx: click.Context, name: str) -> None:
    """Delete a tag.

    Usage: gitui tag-delete <name>
    """
    api = GitUIAPI(ctx.obj["directory"])
    result = api.delete_tag(name)
    output_result(result, ctx.obj["json_output"], ctx.obj["output"], ctx.obj["quiet"])


@main.command()
@click.argument("commit_sha", required=False)
@click.pass_context
def diff(ctx: click.Context, commit_sha: Optional[str]) -> None:
    """Show diff.

    Usage: gitui diff [commit]
    """
    api = GitUIAPI(ctx.obj["directory"])

    if commit_sha:
        result = api.get_commit_diff(commit_sha)
    else:
        result = api.get_status()
        if result.success and result.data:
            result = api.get_file_diff(
                result.data.staged_files[0][0] if result.data.staged_files else ""
            )

    if not result.success:
        console.print(f"[red]Error: {result.error}[/red]")
        return

    if ctx.obj["json_output"]:
        output_result(
            result, ctx.obj["json_output"], ctx.obj["output"], ctx.obj["quiet"]
        )
        return

    if isinstance(result.data, list):
        for file_diff in result.data:
            console.print(f"[bold]{file_diff.path}[/bold]")
            syntax = Syntax(file_diff.diff_text, "diff", theme="monokai")
            console.print(syntax)


@main.command()
@click.argument("commit_sha")
@click.pass_context
def revert(ctx: click.Context, commit_sha: str) -> None:
    """Revert a commit.

    Usage: gitui revert <commit>
    """
    api = GitUIAPI(ctx.obj["directory"])
    result = api.revert_commit(commit_sha)
    output_result(result, ctx.obj["json_output"], ctx.obj["output"], ctx.obj["quiet"])


@main.command()
@click.argument("commit_sha")
@click.pass_context
def cherry_pick(ctx: click.Context, commit_sha: str) -> None:
    """Cherry-pick a commit.

    Usage: gitui cherry-pick <commit>
    """
    api = GitUIAPI(ctx.obj["directory"])
    result = api.cherry_pick(commit_sha)
    output_result(result, ctx.obj["json_output"], ctx.obj["output"], ctx.obj["quiet"])


@main.command()
@click.argument("path", type=click.Path())
@click.pass_context
def blame(ctx: click.Context, path: str) -> None:
    """Show blame for a file.

    Usage: gitui blame <file>
    """
    api = GitUIAPI(ctx.obj["directory"])
    result = api.blame(path)

    if not result.success:
        console.print(f"[red]Error: {result.error}[/red]")
        return

    if ctx.obj["json_output"]:
        output_result(
            result, ctx.obj["json_output"], ctx.obj["output"], ctx.obj["quiet"]
        )
        return

    for entry in result.data:
        console.print(
            f"[yellow]{entry['short_sha']}[/yellow] {entry['author']} {entry['date']}"
        )


if __name__ == "__main__":
    main()
