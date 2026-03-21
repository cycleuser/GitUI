"""GitUI GUI Module - PySide6 graphical user interface.

This module provides a powerful GUI similar to GitHub Desktop with:
- Repository browser and management
- Branch visualization and operations
- Commit history with diff viewer
- File staging area
- Remote management
- Stash management

Uses default PySide6 styling - no custom colors or fonts.
"""

import json
import re
import sys
import webbrowser
from pathlib import Path
from typing import Any, Dict, List, Optional

from PySide6.QtCore import Qt, QTimer, Signal
from PySide6.QtGui import QColor, QFont, QPainter, QPen
from PySide6.QtWidgets import (
    QApplication,
    QCheckBox,
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QFileDialog,
    QGroupBox,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QMainWindow,
    QMenu,
    QMessageBox,
    QPlainTextEdit,
    QPushButton,
    QScrollArea,
    QSplitter,
    QTableWidget,
    QTableWidgetItem,
    QTabWidget,
    QTextEdit,
    QToolBar,
    QVBoxLayout,
    QWidget,
)

from gitui import __version__
from gitui.api import GitUIAPI
from gitui.core import BranchInfo, CommitInfo, StatusInfo

BRANCH_COLORS = [
    QColor(255, 121, 198),
    QColor(189, 147, 249),
    QColor(139, 233, 253),
    QColor(80, 250, 123),
    QColor(255, 184, 108),
    QColor(255, 85, 85),
    QColor(241, 250, 140),
    QColor(98, 114, 164),
]


class CommitGraphWidget(QWidget):
    """Widget that visualizes commit history as a graph."""

    commit_selected = Signal(str)

    def __init__(self, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self._commits: List[CommitInfo] = []
        self._branch_lanes: Dict[str, int] = {}
        self._lane_count = 0
        self._selected_commit: Optional[str] = None
        self.setMinimumHeight(200)
        self._row_height = 28
        self._lane_width = 30
        self._dot_radius = 5
        self._left_padding = 20

    def set_commits(self, commits: List[CommitInfo]) -> None:
        self._commits = commits
        self._calculate_lanes()
        self.setMinimumHeight(len(commits) * self._row_height + 40)
        self.update()

    def _calculate_lanes(self) -> None:
        self._branch_lanes = {}
        self._lane_count = 0
        used_lanes: set = set()

        for commit in self._commits:
            branch_name = commit.branches[0] if commit.branches else "main"
            if branch_name not in self._branch_lanes:
                for i in range(self._lane_count + 1):
                    if i not in used_lanes:
                        self._branch_lanes[branch_name] = i
                        used_lanes.add(i)
                        self._lane_count = max(self._lane_count, i + 1)
                        break
                else:
                    self._branch_lanes[branch_name] = self._lane_count
                    used_lanes.add(self._lane_count)
                    self._lane_count += 1

    def paintEvent(self, event: Any) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)

        if not self._commits:
            painter.drawText(20, 30, "No commits to display")
            return

        for row, commit in enumerate(self._commits):
            y = row * self._row_height + 20
            branch_name = commit.branches[0] if commit.branches else "main"
            lane = self._branch_lanes.get(branch_name, 0)
            x = self._left_padding + lane * self._lane_width

            color_idx = lane % len(BRANCH_COLORS)
            color = BRANCH_COLORS[color_idx]

            if row < len(self._commits) - 1:
                next_commit = self._commits[row + 1]
                next_branch = (
                    next_commit.branches[0] if next_commit.branches else "main"
                )
                next_lane = self._branch_lanes.get(next_branch, 0)
                next_x = self._left_padding + next_lane * self._lane_width

                pen = QPen(color, 2)
                painter.setPen(pen)
                painter.drawLine(
                    x,
                    y + self._dot_radius,
                    next_x,
                    y + self._row_height - self._dot_radius,
                )

            pen = (
                QPen(color, 2)
                if commit.sha == self._selected_commit
                else QPen(color, 1)
            )
            painter.setPen(pen)
            painter.setBrush(color)
            painter.drawEllipse(
                x - self._dot_radius,
                y - self._dot_radius,
                self._dot_radius * 2,
                self._dot_radius * 2,
            )

            painter.setPen(QPen(QColor(200, 200, 200)))
            font = QFont("monospace", 9)
            painter.setFont(font)
            text_x = self._left_padding + self._lane_count * self._lane_width + 10
            painter.drawText(
                text_x,
                y + 4,
                f"{commit.short_sha} {commit.message.split(chr(10))[0][:50]}",
            )

    def mousePressEvent(self, event: Any) -> None:
        row = (event.y() - 10) // self._row_height
        if 0 <= row < len(self._commits):
            self._selected_commit = self._commits[row].sha
            self.commit_selected.emit(self._selected_commit)
            self.update()


RECENT_REPOS_FILE = Path.home() / ".gitui" / "recent_repos.json"
MAX_RECENT_REPOS = 10


class MainWindow(QMainWindow):
    """Main GitUI window.

    Provides a comprehensive git interface with:
    - Left sidebar: Branches, Remotes, Tags, Stashes
    - Center: Changes view, History view
    - Right: Diff viewer
    - Bottom: Action bar
    """

    status_changed = Signal()

    def __init__(self, repo_path: Optional[Path] = None) -> None:
        super().__init__()
        self.setWindowTitle(f"GitUI v{__version__}")
        self.setMinimumSize(1200, 800)

        self._api = GitUIAPI()
        self._current_path = repo_path
        self._selected_files: List[str] = []
        self._recent_repos: List[str] = []

        self._load_recent_repos()
        self._setup_menubar()
        self._setup_toolbar()
        self._setup_central_widget()
        self._setup_statusbar()

        if repo_path:
            self._open_repository(repo_path)

        self._refresh_timer = QTimer()
        self._refresh_timer.timeout.connect(self._refresh_status)
        self._refresh_timer.start(5000)

    def closeEvent(self, event: Any) -> None:
        """Handle window close event."""
        self._refresh_timer.stop()
        if self._api is not None:
            self._api.close_repository()
        event.accept()

    def _load_recent_repos(self) -> None:
        if RECENT_REPOS_FILE.exists():
            try:
                self._recent_repos = json.loads(RECENT_REPOS_FILE.read_text())
            except (OSError, json.JSONDecodeError):
                self._recent_repos = []

    def _save_recent_repos(self) -> None:
        RECENT_REPOS_FILE.parent.mkdir(parents=True, exist_ok=True)
        RECENT_REPOS_FILE.write_text(json.dumps(self._recent_repos))

    def _add_recent_repo(self, path: Path) -> None:
        path_str = str(path)
        if path_str in self._recent_repos:
            self._recent_repos.remove(path_str)
        self._recent_repos.insert(0, path_str)
        self._recent_repos = self._recent_repos[:MAX_RECENT_REPOS]
        self._save_recent_repos()
        self._update_recent_menu()

    def _update_recent_menu(self) -> None:
        self._recent_menu.clear()
        for repo_path in self._recent_repos:
            path = Path(repo_path)
            if path.exists():
                action = self._recent_menu.addAction(path.name)
                action.setData(repo_path)
                action.triggered.connect(
                    lambda checked, p=repo_path: self._open_repository(Path(p))
                )
        if not self._recent_repos:
            no_recent = self._recent_menu.addAction("No recent repositories")
            no_recent.setEnabled(False)

    def _setup_menubar(self) -> None:
        menubar = self.menuBar()

        file_menu = menubar.addMenu("&File")

        open_action = file_menu.addAction("&Open Repository...")
        open_action.setShortcut("Ctrl+O")
        open_action.triggered.connect(self._open_repository_dialog)

        clone_action = file_menu.addAction("&Clone Repository...")
        clone_action.setShortcut("Ctrl+Shift+O")
        clone_action.triggered.connect(self._clone_repository_dialog)

        init_action = file_menu.addAction("&Initialize Repository...")
        init_action.triggered.connect(self._init_repository_dialog)

        file_menu.addSeparator()

        recent_menu = file_menu.addMenu("Recent &Repositories")
        self._recent_menu = recent_menu

        file_menu.addSeparator()

        quit_action = file_menu.addAction("&Quit")
        quit_action.setShortcut("Ctrl+Q")
        quit_action.triggered.connect(self.close)

        edit_menu = menubar.addMenu("&Edit")

        gitignore_action = edit_menu.addAction("Edit .gitignore")
        gitignore_action.triggered.connect(self._edit_gitignore)

        settings_action = edit_menu.addAction("&Settings...")
        settings_action.setShortcut("Ctrl+,")
        settings_action.triggered.connect(self._show_settings)

        repository_menu = menubar.addMenu("&Repository")

        fetch_action = repository_menu.addAction("&Fetch")
        fetch_action.setShortcut("Ctrl+Shift+F")
        fetch_action.triggered.connect(self._fetch)

        pull_action = repository_menu.addAction("&Pull")
        pull_action.setShortcut("Ctrl+Shift+P")
        pull_action.triggered.connect(self._pull)

        push_action = repository_menu.addAction("&Push")
        push_action.setShortcut("Ctrl+P")
        push_action.triggered.connect(self._push)

        repository_menu.addSeparator()

        create_pr_action = repository_menu.addAction("Create Pull &Request...")
        create_pr_action.setShortcut("Ctrl+R")
        create_pr_action.triggered.connect(self._create_pull_request)

        repository_menu.addSeparator()

        stash_action = repository_menu.addAction("&Stash Changes")
        stash_action.triggered.connect(self._stash)

        pop_stash_action = repository_menu.addAction("Pop &Stash")
        pop_stash_action.triggered.connect(self._pop_stash)

        repository_menu.addSeparator()

        cherry_pick_action = repository_menu.addAction("Cherry-&Pick...")
        cherry_pick_action.triggered.connect(self._cherry_pick_dialog)

        branch_menu = menubar.addMenu("&Branch")

        new_branch_action = branch_menu.addAction("&New Branch...")
        new_branch_action.setShortcut("Ctrl+N")
        new_branch_action.triggered.connect(self._new_branch_dialog)

        rename_action = branch_menu.addAction("&Rename Branch...")
        rename_action.triggered.connect(self._rename_branch_dialog)

        delete_action = branch_menu.addAction("&Delete Branch...")
        delete_action.triggered.connect(self._delete_branch_dialog)

        branch_menu.addSeparator()

        merge_action = branch_menu.addAction("&Merge...")
        merge_action.triggered.connect(self._merge_dialog)

        rebase_action = branch_menu.addAction("&Rebase...")
        rebase_action.triggered.connect(self._rebase_dialog)

        view_menu = menubar.addMenu("&View")

        refresh_action = view_menu.addAction("&Refresh")
        refresh_action.setShortcut("F5")
        refresh_action.triggered.connect(self._refresh_status)

        view_menu.addSeparator()

        changes_action = view_menu.addAction("&Changes")
        changes_action.setShortcut("Ctrl+1")
        changes_action.triggered.connect(lambda: self._tab_widget.setCurrentIndex(0))

        history_action = view_menu.addAction("&History")
        history_action.setShortcut("Ctrl+2")
        history_action.triggered.connect(lambda: self._tab_widget.setCurrentIndex(1))

        help_menu = menubar.addMenu("&Help")

        shortcuts_action = help_menu.addAction("&Keyboard Shortcuts")
        shortcuts_action.setShortcut("Ctrl+?")
        shortcuts_action.triggered.connect(self._show_shortcuts)

        help_menu.addSeparator()

        about_action = help_menu.addAction("&About")
        about_action.triggered.connect(self._show_about)

    def _setup_toolbar(self) -> None:
        toolbar = QToolBar("Main Toolbar")
        self.addToolBar(toolbar)

        toolbar.addAction("Open", self._open_repository_dialog)
        toolbar.addAction("Fetch", self._fetch)
        toolbar.addAction("Pull", self._pull)
        toolbar.addAction("Push", self._push)

        self._branch_combo = QComboBox()
        self._branch_combo.setMinimumWidth(200)
        self._branch_combo.currentTextChanged.connect(self._checkout_branch)
        toolbar.addWidget(self._branch_combo)

    def _setup_central_widget(self) -> None:
        central = QWidget()
        self.setCentralWidget(central)

        main_layout = QHBoxLayout(central)

        sidebar = self._create_sidebar()
        main_layout.addWidget(sidebar)

        content_splitter = QSplitter(Qt.Horizontal)

        center_widget = self._create_center_widget()
        content_splitter.addWidget(center_widget)

        diff_widget = self._create_diff_widget()
        content_splitter.addWidget(diff_widget)

        content_splitter.setSizes([700, 500])
        main_layout.addWidget(content_splitter)

    def _create_sidebar(self) -> QWidget:
        sidebar = QWidget()
        sidebar.setMaximumWidth(250)
        layout = QVBoxLayout(sidebar)

        branches_group = QGroupBox("Branches")
        branches_layout = QVBoxLayout(branches_group)
        self._branches_list = QListWidget()
        self._branches_list.itemDoubleClicked.connect(self._branch_double_clicked)
        branches_layout.addWidget(self._branches_list)
        layout.addWidget(branches_group)

        remotes_group = QGroupBox("Remotes")
        remotes_layout = QVBoxLayout(remotes_group)
        self._remotes_list = QListWidget()
        remotes_layout.addWidget(self._remotes_list)
        layout.addWidget(remotes_group)

        tags_group = QGroupBox("Tags")
        tags_layout = QVBoxLayout(tags_group)
        self._tags_list = QListWidget()
        tags_layout.addWidget(self._tags_list)
        layout.addWidget(tags_group)

        stashes_group = QGroupBox("Stashes")
        stashes_layout = QVBoxLayout(stashes_group)
        self._stashes_list = QListWidget()
        self._stashes_list.itemDoubleClicked.connect(self._stash_double_clicked)
        stashes_layout.addWidget(self._stashes_list)
        layout.addWidget(stashes_group)

        return sidebar

    def _create_center_widget(self) -> QWidget:
        center = QWidget()
        layout = QVBoxLayout(center)

        self._tab_widget = QTabWidget()

        changes_widget = self._create_changes_widget()
        self._tab_widget.addTab(changes_widget, "Changes")

        history_widget = self._create_history_widget()
        self._tab_widget.addTab(history_widget, "History")

        layout.addWidget(self._tab_widget)

        action_bar = self._create_action_bar()
        layout.addWidget(action_bar)

        return center

    def _create_changes_widget(self) -> QWidget:
        widget = QWidget()
        layout = QVBoxLayout(widget)

        staged_group = QGroupBox("Staged Changes")
        staged_layout = QVBoxLayout(staged_group)
        self._staged_list = QListWidget()
        self._staged_list.itemSelectionChanged.connect(self._staged_selection_changed)
        self._staged_list.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self._staged_list.customContextMenuRequested.connect(
            self._show_file_context_menu
        )
        staged_layout.addWidget(self._staged_list)
        self._unstage_btn = QPushButton("Unstage")
        self._unstage_btn.clicked.connect(self._unstage_selected)
        staged_layout.addWidget(self._unstage_btn)
        layout.addWidget(staged_group)

        unstaged_group = QGroupBox("Unstaged Changes")
        unstaged_layout = QVBoxLayout(unstaged_group)
        self._unstaged_list = QListWidget()
        self._unstaged_list.itemSelectionChanged.connect(
            self._unstaged_selection_changed
        )
        self._unstaged_list.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self._unstaged_list.customContextMenuRequested.connect(
            self._show_file_context_menu
        )
        unstaged_layout.addWidget(self._unstaged_list)

        unstaged_buttons = QHBoxLayout()
        self._stage_btn = QPushButton("Stage")
        self._stage_btn.clicked.connect(self._stage_selected)
        self._discard_btn = QPushButton("Discard")
        self._discard_btn.clicked.connect(self._discard_selected)
        unstaged_buttons.addWidget(self._stage_btn)
        unstaged_buttons.addWidget(self._discard_btn)
        unstaged_layout.addLayout(unstaged_buttons)
        layout.addWidget(unstaged_group)

        untracked_group = QGroupBox("Untracked Files")
        untracked_layout = QVBoxLayout(untracked_group)
        self._untracked_list = QListWidget()
        self._untracked_list.itemSelectionChanged.connect(
            self._untracked_selection_changed
        )
        self._untracked_list.setContextMenuPolicy(
            Qt.ContextMenuPolicy.CustomContextMenu
        )
        self._untracked_list.customContextMenuRequested.connect(
            self._show_file_context_menu
        )
        untracked_layout.addWidget(self._untracked_list)

        untracked_buttons = QHBoxLayout()
        self._track_btn = QPushButton("Track")
        self._track_btn.clicked.connect(self._track_selected)
        self._ignore_btn = QPushButton("Ignore")
        self._ignore_btn.clicked.connect(self._ignore_selected)
        untracked_buttons.addWidget(self._track_btn)
        untracked_buttons.addWidget(self._ignore_btn)
        untracked_layout.addLayout(untracked_buttons)
        layout.addWidget(untracked_group)

        return widget

    def _create_history_widget(self) -> QWidget:
        widget = QWidget()
        layout = QVBoxLayout(widget)

        graph_view_label = QLabel("Commit Graph")
        graph_view_label.setStyleSheet("font-weight: bold;")
        layout.addWidget(graph_view_label)

        self._commit_graph = CommitGraphWidget()
        self._commit_graph.commit_selected.connect(self._on_graph_commit_selected)

        graph_scroll = QScrollArea()
        graph_scroll.setWidget(self._commit_graph)
        graph_scroll.setWidgetResizable(False)
        graph_scroll.setMinimumHeight(200)
        layout.addWidget(graph_scroll)

        self._commits_table = QTableWidget()
        self._commits_table.setColumnCount(5)
        self._commits_table.setHorizontalHeaderLabels(
            ["SHA", "Message", "Author", "Date", "Branches"]
        )
        self._commits_table.horizontalHeader().setSectionResizeMode(
            1, QHeaderView.Stretch
        )
        self._commits_table.setSelectionBehavior(QTableWidget.SelectRows)
        self._commits_table.itemSelectionChanged.connect(self._commit_selection_changed)
        layout.addWidget(self._commits_table)

        return widget

    def _create_diff_widget(self) -> QWidget:
        widget = QWidget()
        layout = QVBoxLayout(widget)

        diff_group = QGroupBox("Diff")
        diff_layout = QVBoxLayout(diff_group)
        self._diff_view = QTextEdit()
        self._diff_view.setReadOnly(True)
        self._diff_view.setFontFamily("monospace")
        diff_layout.addWidget(self._diff_view)
        layout.addWidget(diff_group)

        return widget

    def _create_action_bar(self) -> QWidget:
        widget = QWidget()
        layout = QHBoxLayout(widget)

        commit_group = QGroupBox("Commit")
        commit_layout = QHBoxLayout(commit_group)

        self._commit_message = QPlainTextEdit()
        self._commit_message.setPlaceholderText("Commit message...")
        self._commit_message.setMaximumHeight(80)
        commit_layout.addWidget(self._commit_message)

        commit_buttons = QVBoxLayout()
        self._commit_btn = QPushButton("Commit")
        self._commit_btn.clicked.connect(self._commit)
        self._amend_btn = QPushButton("Amend")
        self._amend_btn.clicked.connect(self._amend)
        commit_buttons.addWidget(self._commit_btn)
        commit_buttons.addWidget(self._amend_btn)
        commit_layout.addLayout(commit_buttons)

        layout.addWidget(commit_group)

        return widget

    def _setup_statusbar(self) -> None:
        self.statusBar().showMessage("Ready")

    def _open_repository(self, path: Path) -> None:
        result = self._api.open_repository(path)
        if result.success:
            self._current_path = path
            self.setWindowTitle(f"GitUI - {path.name}")
            self._add_recent_repo(path)
            self._refresh_status()
            self.statusBar().showMessage(f"Opened: {path}")
        else:
            QMessageBox.critical(
                self, "Error", f"Failed to open repository: {result.error}"
            )

    def _open_repository_dialog(self) -> None:
        path = QFileDialog.getExistingDirectory(self, "Open Repository")
        if path:
            self._open_repository(Path(path))

    def _clone_repository_dialog(self) -> None:
        dialog = CloneDialog(self)
        if dialog.exec() == QDialog.Accepted:
            url = dialog.url()
            path = dialog.path()
            result = GitUIAPI.clone(url, path)
            if result.success:
                self._open_repository(Path(path))
            else:
                QMessageBox.critical(self, "Error", f"Failed to clone: {result.error}")

    def _init_repository_dialog(self) -> None:
        path = QFileDialog.getExistingDirectory(self, "Initialize Repository")
        if path:
            result = GitUIAPI.init(path)
            if result.success:
                self._open_repository(Path(path))
            else:
                QMessageBox.critical(
                    self, "Error", f"Failed to initialize: {result.error}"
                )

    def _refresh_status(self) -> None:
        if not self._current_path:
            return

        status_result = self._api.get_status()
        if status_result.success and status_result.data:
            self._update_status_display(status_result.data)

        branches_result = self._api.get_branches()
        if branches_result.success and branches_result.data:
            self._update_branches_display(branches_result.data)

        commits_result = self._api.get_commits(limit=100)
        if commits_result.success and commits_result.data:
            self._update_commits_display(commits_result.data)

        remotes_result = self._api.get_remotes()
        if remotes_result.success and remotes_result.data:
            self._update_remotes_display(remotes_result.data)

        tags_result = self._api.get_tags()
        if tags_result.success and tags_result.data:
            self._update_tags_display(tags_result.data)

        stashes_result = self._api.get_stashes()
        if stashes_result.success and stashes_result.data:
            self._update_stashes_display(stashes_result.data)

    def _update_status_display(self, status: StatusInfo) -> None:
        self._staged_list.clear()
        for path, file_status in status.staged_files:
            item = QListWidgetItem(f"[{file_status.value}] {path}")
            item.setData(Qt.UserRole, path)
            self._staged_list.addItem(item)

        self._unstaged_list.clear()
        for path, file_status in status.unstaged_files:
            item = QListWidgetItem(f"[{file_status.value}] {path}")
            item.setData(Qt.UserRole, path)
            self._unstaged_list.addItem(item)

        self._untracked_list.clear()
        for path in status.untracked_files:
            item = QListWidgetItem(path)
            item.setData(Qt.UserRole, path)
            self._untracked_list.addItem(item)

        if status.ahead or status.behind:
            self.statusBar().showMessage(
                f"Branch: {status.branch} | ↑{status.ahead} ↓{status.behind}"
            )
        else:
            self.statusBar().showMessage(f"Branch: {status.branch}")

    def _update_branches_display(self, branches: List[BranchInfo]) -> None:
        self._branches_list.clear()
        self._branch_combo.clear()

        for branch in branches:
            if not branch.is_remote:
                item = QListWidgetItem(branch.name)
                if branch.is_current:
                    item.setText(f"* {branch.name}")
                self._branches_list.addItem(item)
                self._branch_combo.addItem(branch.name)

                if branch.is_current:
                    self._branch_combo.setCurrentText(branch.name)

    def _update_commits_display(self, commits: List[CommitInfo]) -> None:
        self._commits_table.setRowCount(len(commits))

        for row, commit in enumerate(commits):
            self._commits_table.setItem(row, 0, QTableWidgetItem(commit.short_sha))
            self._commits_table.setItem(
                row, 1, QTableWidgetItem(commit.message.split("\n")[0])
            )
            self._commits_table.setItem(row, 2, QTableWidgetItem(commit.author))
            self._commits_table.setItem(
                row, 3, QTableWidgetItem(str(commit.date.date()))
            )
            self._commits_table.setItem(
                row, 4, QTableWidgetItem(", ".join(commit.branches))
            )

        self._commit_graph.set_commits(commits)

    def _on_graph_commit_selected(self, sha: str) -> None:
        result = self._api.get_commit_diff(sha)
        if result.success and result.data:
            diff_text = "\n".join(f.diff_text for f in result.data)
            self._diff_view.setPlainText(diff_text)

    def _update_remotes_display(self, remotes: List[Any]) -> None:
        self._remotes_list.clear()
        for remote in remotes:
            self._remotes_list.addItem(f"{remote.name}: {remote.url}")

    def _update_tags_display(self, tags: List[Dict[str, Any]]) -> None:
        self._tags_list.clear()
        for tag in tags:
            self._tags_list.addItem(tag["name"])

    def _update_stashes_display(self, stashes: List[Any]) -> None:
        self._stashes_list.clear()
        for stash in stashes:
            self._stashes_list.addItem(f"stash@{{{stash.index}}}: {stash.message}")

    def _stage_selected(self) -> None:
        paths = [
            self._unstaged_list.item(i).data(Qt.UserRole)
            for i in self._unstaged_list.selectedItems()
        ]
        if paths:
            result = self._api.stage_files(paths)
            if result.success:
                self._refresh_status()
            else:
                QMessageBox.warning(self, "Error", f"Failed to stage: {result.error}")

    def _unstage_selected(self) -> None:
        paths = [
            self._staged_list.item(i).data(Qt.UserRole)
            for i in self._staged_list.selectedItems()
        ]
        if paths:
            result = self._api.unstage_files(paths)
            if result.success:
                self._refresh_status()
            else:
                QMessageBox.warning(self, "Error", f"Failed to unstage: {result.error}")

    def _track_selected(self) -> None:
        paths = [
            self._untracked_list.item(i).data(Qt.UserRole)
            for i in self._untracked_list.selectedItems()
        ]
        if paths:
            result = self._api.stage_files(paths)
            if result.success:
                self._refresh_status()
            else:
                QMessageBox.warning(self, "Error", f"Failed to track: {result.error}")

    def _discard_selected(self) -> None:
        paths = [
            self._unstaged_list.item(i).data(Qt.UserRole)
            for i in self._unstaged_list.selectedItems()
        ]
        if paths:
            reply = QMessageBox.question(
                self,
                "Confirm",
                f"Discard changes to {len(paths)} file(s)?",
                QMessageBox.Yes | QMessageBox.No,
            )
            if reply == QMessageBox.Yes:
                result = self._api.discard_changes(paths)
                if result.success:
                    self._refresh_status()
                else:
                    QMessageBox.warning(
                        self, "Error", f"Failed to discard: {result.error}"
                    )

    def _ignore_selected(self) -> None:
        paths = [
            self._untracked_list.item(i).data(Qt.UserRole)
            for i in self._untracked_list.selectedItems()
        ]
        if paths and self._current_path:
            gitignore_path = self._current_path / ".gitignore"
            existing = ""
            if gitignore_path.exists():
                existing = gitignore_path.read_text()
            new_entries = "\n".join(paths)
            gitignore_path.write_text(existing + "\n" + new_entries + "\n")
            self._refresh_status()

    def _show_file_context_menu(self, position: Any) -> None:
        widget = self.sender()
        if not isinstance(widget, QListWidget):
            return
        items = widget.selectedItems()
        if not items:
            return

        path = items[0].data(Qt.UserRole)
        menu = QMenu(self)

        history_action = menu.addAction("Show History")
        history_action.triggered.connect(lambda: self._show_file_history(path))

        blame_action = menu.addAction("Show Blame")
        blame_action.triggered.connect(lambda: self._show_blame(path))

        menu.addSeparator()

        copy_path_action = menu.addAction("Copy Path")
        copy_path_action.triggered.connect(lambda: self._copy_to_clipboard(path))

        menu.exec(widget.mapToGlobal(position))

    def _copy_to_clipboard(self, text: str) -> None:
        clipboard = QApplication.clipboard()
        if clipboard:
            clipboard.setText(text)
            self.statusBar().showMessage(f"Copied: {text}", 2000)

    def _staged_selection_changed(self) -> None:
        items = self._staged_list.selectedItems()
        if items:
            path = items[0].data(Qt.UserRole)
            result = self._api.get_file_diff(path, staged=True)
            if result.success and result.data:
                self._diff_view.setPlainText(result.data.diff_text)

    def _unstaged_selection_changed(self) -> None:
        items = self._unstaged_list.selectedItems()
        if items:
            path = items[0].data(Qt.UserRole)
            result = self._api.get_file_diff(path, staged=False)
            if result.success and result.data:
                self._diff_view.setPlainText(result.data.diff_text)

    def _untracked_selection_changed(self) -> None:
        items = self._untracked_list.selectedItems()
        if items:
            self._diff_view.setPlainText("Untracked file")

    def _commit_selection_changed(self) -> None:
        rows = self._commits_table.selectedItems()
        if rows:
            sha = self._commits_table.item(rows[0].row(), 0).text()
            result = self._api.get_commit_diff(sha)
            if result.success and result.data:
                diff_text = "\n".join(f.diff_text for f in result.data)
                self._diff_view.setPlainText(diff_text)

    def _commit(self) -> None:
        message = self._commit_message.toPlainText().strip()
        if not message:
            QMessageBox.warning(self, "Error", "Commit message required")
            return

        result = self._api.commit(message)
        if result.success:
            self._commit_message.clear()
            self._refresh_status()
        else:
            QMessageBox.warning(self, "Error", f"Failed to commit: {result.error}")

    def _amend(self) -> None:
        message = self._commit_message.toPlainText().strip() or None
        result = self._api.amend_commit(message)
        if result.success:
            self._commit_message.clear()
            self._refresh_status()
        else:
            QMessageBox.warning(self, "Error", f"Failed to amend: {result.error}")

    def _fetch(self) -> None:
        result = self._api.fetch()
        if result.success:
            self.statusBar().showMessage("Fetch completed")
            self._refresh_status()
        else:
            QMessageBox.warning(self, "Error", f"Failed to fetch: {result.error}")

    def _pull(self) -> None:
        result = self._api.pull()
        if result.success:
            self.statusBar().showMessage("Pull completed")
            self._refresh_status()
        else:
            QMessageBox.warning(self, "Error", f"Failed to pull: {result.error}")

    def _push(self) -> None:
        result = self._api.push()
        if result.success:
            self.statusBar().showMessage("Push completed")
            self._refresh_status()
        else:
            QMessageBox.warning(self, "Error", f"Failed to push: {result.error}")

    def _stash(self) -> None:
        result = self._api.stash()
        if result.success:
            self._refresh_status()
        else:
            QMessageBox.warning(self, "Error", f"Failed to stash: {result.error}")

    def _pop_stash(self) -> None:
        result = self._api.pop_stash()
        if result.success:
            self._refresh_status()
        else:
            QMessageBox.warning(self, "Error", f"Failed to pop stash: {result.error}")

    def _branch_double_clicked(self, item: QListWidgetItem) -> None:
        name = item.text().replace("* ", "")
        result = self._api.checkout_branch(name)
        if result.success:
            self._refresh_status()
        else:
            QMessageBox.warning(self, "Error", f"Failed to checkout: {result.error}")

    def _stash_double_clicked(self, item: QListWidgetItem) -> None:
        self._pop_stash()

    def _checkout_branch(self, name: str) -> None:
        if name and self._current_path:
            result = self._api.checkout_branch(name)
            if result.success:
                self._refresh_status()

    def _new_branch_dialog(self) -> None:
        dialog = NewBranchDialog(self)
        if dialog.exec() == QDialog.Accepted:
            name = dialog.branch_name()
            result = self._api.create_branch(name, checkout=dialog.checkout())
            if result.success:
                self._refresh_status()
            else:
                QMessageBox.warning(
                    self, "Error", f"Failed to create branch: {result.error}"
                )

    def _rename_branch_dialog(self) -> None:
        result = self._api.get_branches()
        if not result.success or not result.data:
            QMessageBox.warning(self, "Error", "Failed to get branches")
            return

        branches = [b.name for b in result.data if not b.is_remote]
        current = ""
        for b in result.data:
            if b.is_current:
                current = b.name
                break

        dialog = RenameBranchDialog(branches, current, self)
        if dialog.exec() == QDialog.Accepted:
            old_name = dialog.old_name()
            new_name = dialog.new_name()
            if not new_name:
                QMessageBox.warning(self, "Error", "New name required")
                return
            result = self._api.rename_branch(old_name, new_name)
            if result.success:
                self._refresh_status()
            else:
                QMessageBox.warning(
                    self, "Error", f"Failed to rename branch: {result.error}"
                )

    def _delete_branch_dialog(self) -> None:
        result = self._api.get_branches()
        if not result.success or not result.data:
            QMessageBox.warning(self, "Error", "Failed to get branches")
            return

        branches = [b.name for b in result.data if not b.is_remote]
        current = ""
        for b in result.data:
            if b.is_current:
                current = b.name
                break

        dialog = DeleteBranchDialog(branches, current, self)
        if dialog.exec() == QDialog.Accepted:
            branch_name = dialog.branch()
            force = dialog.force()
            result = self._api.delete_branch(branch_name, force)
            if result.success:
                self._refresh_status()
            else:
                QMessageBox.warning(
                    self, "Error", f"Failed to delete branch: {result.error}"
                )

    def _merge_dialog(self) -> None:
        result = self._api.get_branches()
        if not result.success or not result.data:
            QMessageBox.warning(self, "Error", "Failed to get branches")
            return

        branches = [b.name for b in result.data if not b.is_remote]
        current = ""
        for b in result.data:
            if b.is_current:
                current = b.name
                break

        dialog = MergeDialog(branches, current, self)
        if dialog.exec() == QDialog.Accepted:
            branch_to_merge = dialog.branch()
            no_ff = dialog.no_ff()
            message = dialog.message()
            result = self._api.merge(branch_to_merge, no_ff, message)
            if result.success:
                self._refresh_status()
                QMessageBox.information(
                    self, "Success", f"Merged {branch_to_merge} into {current}"
                )
            else:
                if "CONFLICT" in result.error.upper():
                    self._show_conflict_dialog()
                else:
                    QMessageBox.warning(
                        self, "Error", f"Failed to merge: {result.error}"
                    )

    def _rebase_dialog(self) -> None:
        result = self._api.get_branches()
        if not result.success or not result.data:
            QMessageBox.warning(self, "Error", "Failed to get branches")
            return

        branches = [b.name for b in result.data if not b.is_remote]
        current = ""
        for b in result.data:
            if b.is_current:
                current = b.name
                break

        dialog = RebaseDialog(branches, current, self)
        if dialog.exec() == QDialog.Accepted:
            onto = dialog.onto()
            result = self._api.rebase(onto)
            if result.success:
                self._refresh_status()
                QMessageBox.information(
                    self, "Success", f"Rebased {current} onto {onto}"
                )
            else:
                if "CONFLICT" in result.error.upper():
                    self._show_conflict_dialog()
                else:
                    QMessageBox.warning(
                        self, "Error", f"Failed to rebase: {result.error}"
                    )

    def _show_conflict_dialog(self) -> None:
        status_result = self._api.get_status()
        if status_result.success and status_result.data:
            conflicts = status_result.data.conflicted_files
            if conflicts:
                dialog = ConflictResolutionDialog(conflicts, self)
                dialog.exec()
            else:
                QMessageBox.information(self, "Info", "No conflicts found")

    def _show_file_history(self, path: str) -> None:
        result = self._api.log(path=path, limit=100)
        if result.success and result.data:
            dialog = FileHistoryDialog(path, result.data, self)
            dialog.exec()
        else:
            QMessageBox.warning(
                self, "Error", f"Failed to get file history: {result.error}"
            )

    def _show_blame(self, path: str) -> None:
        result = self._api.blame(path)
        if result.success and result.data:
            dialog = BlameDialog(path, result.data, self)
            dialog.exec()
        else:
            QMessageBox.warning(self, "Error", f"Failed to get blame: {result.error}")

    def _cherry_pick_dialog(self) -> None:
        result = self._api.get_commits(limit=50)
        if result.success and result.data:
            dialog = CherryPickDialog(result.data, self)
            if dialog.exec() == QDialog.Accepted:
                sha = dialog.commit_sha()
                if not sha:
                    QMessageBox.warning(self, "Error", "Commit SHA required")
                    return
                cp_result = self._api.cherry_pick(sha, dialog.no_commit())
                if cp_result.success:
                    self._refresh_status()
                    QMessageBox.information(self, "Success", f"Cherry-picked {sha[:7]}")
                else:
                    if "CONFLICT" in cp_result.error.upper():
                        self._show_conflict_dialog()
                    else:
                        QMessageBox.warning(
                            self, "Error", f"Failed to cherry-pick: {cp_result.error}"
                        )
        else:
            QMessageBox.warning(self, "Error", "Failed to get commits")

    def _edit_gitignore(self) -> None:
        if not self._current_path:
            QMessageBox.warning(self, "Error", "No repository open")
            return
        gitignore_path = self._current_path / ".gitignore"
        dialog = GitignoreDialog(gitignore_path, self)
        if dialog.exec() == QDialog.Accepted:
            content = dialog.content()
            gitignore_path.write_text(content)
            self._refresh_status()

    def _create_pull_request(self) -> None:
        if not self._current_path:
            QMessageBox.warning(self, "Error", "No repository open")
            return

        result = self._api.get_remotes()
        if not result.success or not result.data:
            QMessageBox.warning(self, "Error", "No remotes configured")
            return

        remote_url = result.data[0].url if result.data else ""

        github_match = re.match(
            r"(?:https?://|git@)github\.com[:/]([^/]+)/([^/.]+)", remote_url
        )
        gitlab_match = re.match(
            r"(?:https?://|git@)gitlab\.com[:/]([^/]+)/([^/.]+)", remote_url
        )

        if github_match:
            owner, repo = github_match.groups()
            branch_result = self._api.get_branches()
            current_branch = ""
            if branch_result.success and branch_result.data:
                for b in branch_result.data:
                    if b.is_current:
                        current_branch = b.name
                        break
            dialog = CreatePullRequestDialog(
                owner, repo, current_branch, "github", self
            )
            if dialog.exec() == QDialog.Accepted:
                url = f"https://github.com/{owner}/{repo}/compare/{dialog.base_branch()}...{dialog.head_branch()}?expand=1"
                if dialog.title():
                    url += f"&title={dialog.title()}"
                webbrowser.open(url)
        elif gitlab_match:
            owner, repo = gitlab_match.groups()
            branch_result = self._api.get_branches()
            current_branch = ""
            if branch_result.success and branch_result.data:
                for b in branch_result.data:
                    if b.is_current:
                        current_branch = b.name
                        break
            dialog = CreatePullRequestDialog(
                owner, repo, current_branch, "gitlab", self
            )
            if dialog.exec() == QDialog.Accepted:
                url = f"https://gitlab.com/{owner}/{repo}/-/merge_requests/new?merge_request[source_branch]={dialog.head_branch()}&merge_request[target_branch]={dialog.base_branch()}"
                if dialog.title():
                    url += f"&merge_request[title]={dialog.title()}"
                webbrowser.open(url)
        else:
            QMessageBox.information(
                self,
                "Info",
                f"Could not detect GitHub/GitLab remote.\n\nRemote URL: {remote_url}\n\nPlease create the PR manually in your browser.",
            )

    def _show_settings(self) -> None:
        dialog = SettingsDialog(self)
        dialog.exec()

    def _show_shortcuts(self) -> None:
        dialog = KeyboardShortcutsDialog(self)
        dialog.exec()

    def _show_about(self) -> None:
        QMessageBox.about(
            self,
            "About GitUI",
            f"GitUI v{__version__}\n\n"
            "A powerful GUI alternative for GitHub Desktop.\n\n"
            "Licensed under GPLv3.",
        )


class CloneDialog(QDialog):
    """Dialog for cloning a repository."""

    def __init__(self, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self.setWindowTitle("Clone Repository")

        layout = QVBoxLayout(self)

        url_layout = QHBoxLayout()
        url_layout.addWidget(QLabel("URL:"))
        self._url_edit = QLineEdit()
        self._url_edit.setPlaceholderText("https://github.com/user/repo.git")
        url_layout.addWidget(self._url_edit)
        layout.addLayout(url_layout)

        path_layout = QHBoxLayout()
        path_layout.addWidget(QLabel("Path:"))
        self._path_edit = QLineEdit()
        path_layout.addWidget(self._path_edit)
        browse_btn = QPushButton("Browse")
        browse_btn.clicked.connect(self._browse)
        path_layout.addWidget(browse_btn)
        layout.addLayout(path_layout)

        buttons = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)

    def _browse(self) -> None:
        path = QFileDialog.getExistingDirectory(self, "Clone Destination")
        if path:
            self._path_edit.setText(path)

    def url(self) -> str:
        return self._url_edit.text()

    def path(self) -> str:
        return self._path_edit.text()


class NewBranchDialog(QDialog):
    """Dialog for creating a new branch."""

    def __init__(self, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self.setWindowTitle("New Branch")

        layout = QVBoxLayout(self)

        name_layout = QHBoxLayout()
        name_layout.addWidget(QLabel("Name:"))
        self._name_edit = QLineEdit()
        name_layout.addWidget(self._name_edit)
        layout.addLayout(name_layout)

        self._checkout_check = QCheckBox("Checkout after creation")
        self._checkout_check.setChecked(True)
        layout.addWidget(self._checkout_check)

        buttons = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)

    def branch_name(self) -> str:
        return self._name_edit.text()

    def checkout(self) -> bool:
        return self._checkout_check.isChecked()


class MergeDialog(QDialog):
    """Dialog for merging a branch."""

    def __init__(
        self, branches: List[str], current_branch: str, parent: Optional[QWidget] = None
    ) -> None:
        super().__init__(parent)
        self.setWindowTitle("Merge Branch")

        layout = QVBoxLayout(self)

        info_label = QLabel(f"Merge into: {current_branch}")
        layout.addWidget(info_label)

        branch_layout = QHBoxLayout()
        branch_layout.addWidget(QLabel("Branch to merge:"))
        self._branch_combo = QComboBox()
        self._branch_combo.addItems([b for b in branches if b != current_branch])
        branch_layout.addWidget(self._branch_combo)
        layout.addLayout(branch_layout)

        self._no_ff_check = QCheckBox("Create a merge commit (no fast-forward)")
        self._no_ff_check.setChecked(True)
        layout.addWidget(self._no_ff_check)

        msg_layout = QHBoxLayout()
        msg_layout.addWidget(QLabel("Message (optional):"))
        self._message_edit = QLineEdit()
        self._message_edit.setPlaceholderText("Merge commit message...")
        msg_layout.addWidget(self._message_edit)
        layout.addLayout(msg_layout)

        buttons = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)

    def branch(self) -> str:
        return self._branch_combo.currentText()

    def no_ff(self) -> bool:
        return self._no_ff_check.isChecked()

    def message(self) -> Optional[str]:
        text = self._message_edit.text().strip()
        return text if text else None


class RebaseDialog(QDialog):
    """Dialog for rebasing."""

    def __init__(
        self, branches: List[str], current_branch: str, parent: Optional[QWidget] = None
    ) -> None:
        super().__init__(parent)
        self.setWindowTitle("Rebase")

        layout = QVBoxLayout(self)

        info_label = QLabel(f"Rebase: {current_branch}")
        layout.addWidget(info_label)

        onto_layout = QHBoxLayout()
        onto_layout.addWidget(QLabel("Onto:"))
        self._onto_combo = QComboBox()
        self._onto_combo.addItems([b for b in branches if b != current_branch])
        onto_layout.addWidget(self._onto_combo)
        layout.addLayout(onto_layout)

        warning_label = QLabel("Warning: Rebase rewrites history. Use with caution.")
        warning_label.setStyleSheet("color: orange;")
        layout.addWidget(warning_label)

        buttons = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)

    def onto(self) -> str:
        return self._onto_combo.currentText()


class RenameBranchDialog(QDialog):
    """Dialog for renaming a branch."""

    def __init__(
        self, branches: List[str], current_branch: str, parent: Optional[QWidget] = None
    ) -> None:
        super().__init__(parent)
        self.setWindowTitle("Rename Branch")

        layout = QVBoxLayout(self)

        branch_layout = QHBoxLayout()
        branch_layout.addWidget(QLabel("Branch:"))
        self._branch_combo = QComboBox()
        self._branch_combo.addItems(branches)
        self._branch_combo.setCurrentText(current_branch)
        branch_layout.addWidget(self._branch_combo)
        layout.addLayout(branch_layout)

        new_name_layout = QHBoxLayout()
        new_name_layout.addWidget(QLabel("New name:"))
        self._new_name_edit = QLineEdit()
        new_name_layout.addWidget(self._new_name_edit)
        layout.addLayout(new_name_layout)

        buttons = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)

    def old_name(self) -> str:
        return self._branch_combo.currentText()

    def new_name(self) -> str:
        return self._new_name_edit.text().strip()


class DeleteBranchDialog(QDialog):
    """Dialog for deleting a branch."""

    def __init__(
        self, branches: List[str], current_branch: str, parent: Optional[QWidget] = None
    ) -> None:
        super().__init__(parent)
        self.setWindowTitle("Delete Branch")

        layout = QVBoxLayout(self)

        branch_layout = QHBoxLayout()
        branch_layout.addWidget(QLabel("Branch:"))
        self._branch_combo = QComboBox()
        deletable = [b for b in branches if b != current_branch]
        self._branch_combo.addItems(deletable)
        branch_layout.addWidget(self._branch_combo)
        layout.addLayout(branch_layout)

        self._force_check = QCheckBox("Force delete (even if unmerged)")
        layout.addWidget(self._force_check)

        warning_label = QLabel("Warning: This action cannot be undone.")
        warning_label.setStyleSheet("color: red;")
        layout.addWidget(warning_label)

        buttons = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)

    def branch(self) -> str:
        return self._branch_combo.currentText()

    def force(self) -> bool:
        return self._force_check.isChecked()


class FileHistoryDialog(QDialog):
    """Dialog showing file history."""

    def __init__(
        self, path: str, commits: List[Any], parent: Optional[QWidget] = None
    ) -> None:
        super().__init__(parent)
        self.setWindowTitle(f"File History: {path}")
        self.setMinimumSize(900, 600)

        layout = QVBoxLayout(self)

        self._commits_table = QTableWidget()
        self._commits_table.setColumnCount(4)
        self._commits_table.setHorizontalHeaderLabels(
            ["SHA", "Author", "Date", "Message"]
        )
        self._commits_table.horizontalHeader().setSectionResizeMode(
            3, QHeaderView.Stretch
        )
        self._commits_table.setSelectionBehavior(QTableWidget.SelectRows)
        self._commits_table.setRowCount(len(commits))

        for row, commit in enumerate(commits):
            self._commits_table.setItem(row, 0, QTableWidgetItem(commit.short_sha))
            self._commits_table.setItem(row, 1, QTableWidgetItem(commit.author))
            self._commits_table.setItem(
                row, 2, QTableWidgetItem(str(commit.date.date()))
            )
            self._commits_table.setItem(
                row, 3, QTableWidgetItem(commit.message.split("\n")[0])
            )

        layout.addWidget(self._commits_table)

        self._diff_view = QTextEdit()
        self._diff_view.setReadOnly(True)
        self._diff_view.setFontFamily("monospace")
        layout.addWidget(self._diff_view)

        self._commits_table.itemSelectionChanged.connect(self._on_selection_changed)
        self._commits = commits

        buttons = QDialogButtonBox(QDialogButtonBox.Close)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)

    def _on_selection_changed(self) -> None:
        rows = self._commits_table.selectedItems()
        if rows:
            idx = rows[0].row()
            if idx < len(self._commits):
                commit = self._commits[idx]
                if hasattr(commit, "diff_text"):
                    self._diff_view.setPlainText(
                        commit.diff_text or "No diff available"
                    )


class BlameDialog(QDialog):
    """Dialog showing blame information for a file."""

    def __init__(
        self,
        path: str,
        blame_data: List[Dict[str, Any]],
        parent: Optional[QWidget] = None,
    ) -> None:
        super().__init__(parent)
        self.setWindowTitle(f"Blame: {path}")
        self.setMinimumSize(800, 600)

        layout = QVBoxLayout(self)

        self._blame_table = QTableWidget()
        self._blame_table.setColumnCount(4)
        self._blame_table.setHorizontalHeaderLabels(
            ["Commit", "Author", "Date", "Lines"]
        )
        self._blame_table.horizontalHeader().setSectionResizeMode(
            1, QHeaderView.Stretch
        )
        self._blame_table.setRowCount(len(blame_data))

        for row, entry in enumerate(blame_data):
            self._blame_table.setItem(
                row, 0, QTableWidgetItem(entry.get("commit", "")[:7])
            )
            self._blame_table.setItem(row, 1, QTableWidgetItem(entry.get("author", "")))
            self._blame_table.setItem(row, 2, QTableWidgetItem(entry.get("date", "")))
            self._blame_table.setItem(
                row, 3, QTableWidgetItem(str(len(entry.get("lines", []))))
            )

        layout.addWidget(self._blame_table)

        buttons = QDialogButtonBox(QDialogButtonBox.Close)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)


class CherryPickDialog(QDialog):
    """Dialog for cherry-picking a commit."""

    def __init__(self, commits: List[Any], parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self.setWindowTitle("Cherry-Pick Commit")

        layout = QVBoxLayout(self)

        commit_layout = QHBoxLayout()
        commit_layout.addWidget(QLabel("Commit SHA:"))
        self._sha_edit = QLineEdit()
        self._sha_edit.setPlaceholderText("Enter commit SHA or select from history")
        commit_layout.addWidget(self._sha_edit)
        layout.addLayout(commit_layout)

        self._commits_combo = QComboBox()
        for commit in commits[:50]:
            self._commits_combo.addItem(
                f"{commit.short_sha} - {commit.message.split(chr(10))[0][:40]}",
                commit.sha,
            )
        layout.addWidget(QLabel("Or select from recent commits:"))
        layout.addWidget(self._commits_combo)
        self._commits_combo.currentIndexChanged.connect(self._on_commit_selected)

        self._no_commit_check = QCheckBox("Stage changes without committing")
        layout.addWidget(self._no_commit_check)

        buttons = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)

    def _on_commit_selected(self, index: int) -> None:
        sha = self._commits_combo.itemData(index)
        if sha:
            self._sha_edit.setText(sha)

    def commit_sha(self) -> str:
        return self._sha_edit.text().strip()

    def no_commit(self) -> bool:
        return self._no_commit_check.isChecked()


class ConflictResolutionDialog(QDialog):
    """Dialog for resolving merge conflicts."""

    def __init__(self, conflicts: List[str], parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self.setWindowTitle("Resolve Conflicts")
        self.setMinimumSize(800, 600)

        layout = QVBoxLayout(self)

        layout.addWidget(QLabel(f"Found {len(conflicts)} conflicted file(s):"))

        self._conflicts_list = QListWidget()
        self._conflicts_list.addItems(conflicts)
        layout.addWidget(self._conflicts_list)

        self._diff_view = QTextEdit()
        self._diff_view.setReadOnly(True)
        self._diff_view.setFontFamily("monospace")
        layout.addWidget(self._diff_view)

        self._conflicts_list.itemSelectionChanged.connect(self._on_selection_changed)

        btn_layout = QHBoxLayout()
        self._ours_btn = QPushButton("Use Ours")
        self._theirs_btn = QPushButton("Use Theirs")
        self._open_editor_btn = QPushButton("Open in Editor")
        btn_layout.addWidget(self._ours_btn)
        btn_layout.addWidget(self._theirs_btn)
        btn_layout.addWidget(self._open_editor_btn)
        layout.addLayout(btn_layout)

        buttons = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)

        self._conflicts = conflicts

    def _on_selection_changed(self) -> None:
        items = self._conflicts_list.selectedItems()
        if items:
            path = items[0].text()
            self._diff_view.setPlainText(
                f"Conflict markers in: {path}\n\n<<<<< HEAD\n...conflicted content...\n=====\n...incoming content...\n>>>>> branch-name"
            )


class GitignoreDialog(QDialog):
    """Dialog for managing .gitignore."""

    def __init__(
        self, gitignore_path: Optional[Path], parent: Optional[QWidget] = None
    ) -> None:
        super().__init__(parent)
        self.setWindowTitle("Edit .gitignore")
        self.setMinimumSize(600, 400)

        layout = QVBoxLayout(self)

        layout.addWidget(QLabel("Patterns to ignore (one per line):"))

        self._editor = QPlainTextEdit()
        self._editor.setFontFamily("monospace")

        if gitignore_path and gitignore_path.exists():
            self._editor.setPlainText(gitignore_path.read_text())
            self._gitignore_path = gitignore_path
        else:
            self._gitignore_path = gitignore_path

        layout.addWidget(self._editor)

        common_patterns = QHBoxLayout()
        common_patterns.addWidget(QLabel("Add common pattern:"))
        pattern_combo = QComboBox()
        pattern_combo.addItems(
            [
                "__pycache__/",
                "*.pyc",
                ".venv/",
                "node_modules/",
                "*.log",
                ".DS_Store",
                "*.swp",
                "dist/",
                "build/",
            ]
        )
        add_pattern_btn = QPushButton("Add")
        add_pattern_btn.clicked.connect(
            lambda: self._editor.appendPlainText(pattern_combo.currentText())
        )
        common_patterns.addWidget(pattern_combo)
        common_patterns.addWidget(add_pattern_btn)
        layout.addLayout(common_patterns)

        buttons = QDialogButtonBox(QDialogButtonBox.Save | QDialogButtonBox.Cancel)
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)

    def content(self) -> str:
        return self._editor.toPlainText()


class SettingsDialog(QDialog):
    """Dialog for application settings."""

    def __init__(self, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self.setWindowTitle("Settings")
        self.setMinimumSize(500, 400)

        layout = QVBoxLayout(self)

        git_group = QGroupBox("Git Configuration")
        git_layout = QVBoxLayout(git_group)

        name_layout = QHBoxLayout()
        name_layout.addWidget(QLabel("User Name:"))
        self._name_edit = QLineEdit()
        self._name_edit.setPlaceholderText("Git user name")
        name_layout.addWidget(self._name_edit)
        git_layout.addLayout(name_layout)

        email_layout = QHBoxLayout()
        email_layout.addWidget(QLabel("User Email:"))
        self._email_edit = QLineEdit()
        self._email_edit.setPlaceholderText("Git user email")
        email_layout.addWidget(self._email_edit)
        git_layout.addLayout(email_layout)

        layout.addWidget(git_group)

        ui_group = QGroupBox("User Interface")
        ui_layout = QVBoxLayout(ui_group)

        self._refresh_interval = QComboBox()
        self._refresh_interval.addItems(
            ["5 seconds", "10 seconds", "30 seconds", "1 minute"]
        )
        ui_layout.addWidget(QLabel("Auto-refresh interval:"))
        ui_layout.addWidget(self._refresh_interval)

        layout.addWidget(ui_group)

        buttons = QDialogButtonBox(QDialogButtonBox.Save | QDialogButtonBox.Cancel)
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)


class KeyboardShortcutsDialog(QDialog):
    """Dialog showing keyboard shortcuts."""

    def __init__(self, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self.setWindowTitle("Keyboard Shortcuts")
        self.setMinimumSize(500, 400)

        layout = QVBoxLayout(self)

        shortcuts = [
            ("Ctrl+O", "Open Repository"),
            ("Ctrl+Shift+O", "Clone Repository"),
            ("Ctrl+Q", "Quit"),
            ("Ctrl+Shift+F", "Fetch"),
            ("Ctrl+Shift+P", "Pull"),
            ("Ctrl+P", "Push"),
            ("Ctrl+N", "New Branch"),
            ("Ctrl+1", "Changes View"),
            ("Ctrl+2", "History View"),
            ("F5", "Refresh"),
        ]

        table = QTableWidget()
        table.setColumnCount(2)
        table.setHorizontalHeaderLabels(["Shortcut", "Action"])
        table.horizontalHeader().setSectionResizeMode(1, QHeaderView.Stretch)
        table.setRowCount(len(shortcuts))

        for row, (shortcut, action) in enumerate(shortcuts):
            table.setItem(row, 0, QTableWidgetItem(shortcut))
            table.setItem(row, 1, QTableWidgetItem(action))

        layout.addWidget(table)

        buttons = QDialogButtonBox(QDialogButtonBox.Close)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)


class CreatePullRequestDialog(QDialog):
    """Dialog for creating a pull request."""

    def __init__(
        self,
        owner: str,
        repo: str,
        current_branch: str,
        platform: str,
        parent: Optional[QWidget] = None,
    ) -> None:
        super().__init__(parent)
        self.setWindowTitle(f"Create Pull Request - {owner}/{repo}")
        self.setMinimumSize(500, 300)

        layout = QVBoxLayout(self)

        info_label = QLabel(f"Repository: {owner}/{repo} ({platform.title()})")
        layout.addWidget(info_label)

        base_layout = QHBoxLayout()
        base_layout.addWidget(QLabel("Base branch (target):"))
        self._base_combo = QComboBox()
        self._base_combo.setEditable(True)
        self._base_combo.addItem("main")
        self._base_combo.addItem("master")
        self._base_combo.addItem("develop")
        base_layout.addWidget(self._base_combo)
        layout.addLayout(base_layout)

        head_layout = QHBoxLayout()
        head_layout.addWidget(QLabel("Head branch (source):"))
        self._head_edit = QLineEdit()
        self._head_edit.setText(current_branch)
        head_layout.addWidget(self._head_edit)
        layout.addLayout(head_layout)

        title_layout = QHBoxLayout()
        title_layout.addWidget(QLabel("Title:"))
        self._title_edit = QLineEdit()
        self._title_edit.setPlaceholderText("PR title (optional)")
        title_layout.addWidget(self._title_edit)
        layout.addLayout(title_layout)

        layout.addWidget(QLabel("Note: This will open your browser to create the PR."))

        buttons = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)

    def base_branch(self) -> str:
        return self._base_combo.currentText()

    def head_branch(self) -> str:
        return self._head_edit.text()

    def title(self) -> str:
        return self._title_edit.text()


def run_gui(repo_path: Optional[Path] = None) -> None:
    """Run the GitUI GUI application.

    Args:
        repo_path: Optional path to a git repository to open.
    """
    app = QApplication(sys.argv)
    app.setApplicationName("GitUI")
    app.setApplicationVersion(__version__)

    window = MainWindow(repo_path)
    window.show()

    sys.exit(app.exec())


def main() -> None:
    """Entry point for GUI."""
    run_gui()


if __name__ == "__main__":
    main()
