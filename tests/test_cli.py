"""Tests for GitUI CLI module."""

from click.testing import CliRunner

from gitui.cli import main


class TestCLI:
    """Tests for CLI commands."""

    def test_version(self) -> None:
        runner = CliRunner()
        result = runner.invoke(main, ["-V"])
        assert result.exit_code == 0
        assert "gitui version" in result.output

    def test_help(self) -> None:
        runner = CliRunner()
        result = runner.invoke(main, ["--help"])
        assert result.exit_code == 0
        assert "GitUI" in result.output

    def test_status_in_non_repo(self, tmp_path) -> None:
        runner = CliRunner()
        with runner.isolated_filesystem(temp_dir=tmp_path):
            result = runner.invoke(main, ["-C", ".", "status"])
            assert result.exit_code != 0 or "Error" in result.output

    def test_json_output(self, temp_repo) -> None:
        runner = CliRunner()
        result = runner.invoke(main, ["-C", str(temp_repo), "--json", "status"])
        assert result.exit_code == 0
        assert '"success"' in result.output or "success" in result.output

    def test_log_command(self, temp_repo) -> None:
        runner = CliRunner()
        result = runner.invoke(main, ["-C", str(temp_repo), "log", "--oneline"])
        assert result.exit_code == 0
        assert "Initial commit" in result.output

    def test_branch_list(self, temp_repo) -> None:
        runner = CliRunner()
        result = runner.invoke(main, ["-C", str(temp_repo), "branch"])
        assert result.exit_code == 0

    def test_tags_command(self, temp_repo) -> None:
        runner = CliRunner()
        result = runner.invoke(main, ["-C", str(temp_repo), "tags"])
        assert result.exit_code == 0

    def test_remotes_command(self, temp_repo) -> None:
        runner = CliRunner()
        result = runner.invoke(main, ["-C", str(temp_repo), "remotes"])
        assert result.exit_code == 0