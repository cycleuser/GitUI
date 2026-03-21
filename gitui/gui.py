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

import sys
from pathlib import Path
from typing import Any, Dict, List, Optional

from PySide6.QtCore import Qt, QTimer, Signal, Slot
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
    QMenuBar,
    QMessageBox,
    QPlainTextEdit,
    QPushButton,
    QSplitter,
    QTabWidget,
    QTableWidget,
    QTableWidgetItem,
    QTextEdit,
    QToolBar,
    QTreeWidget,
    QTreeWidgetItem,
    QVBoxLayout,
    QWidget,
)

from gitui import __version__
from gitui.api import GitUIAPI, ToolResult
from gitui.core import BranchInfo, CommitInfo, FileStatus, StatusInfo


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

        self._setup_menubar()
        self._setup_toolbar()
        self._setup_central_widget()
        self._setup_statusbar()

        if repo_path:
            self._open_repository(repo_path)

        self._refresh_timer = QTimer()
        self._refresh_timer.timeout.connect(self._refresh_status)
        self._refresh_timer.start(5000)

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

        quit_action = file_menu.addAction("&Quit")
        quit_action.setShortcut("Ctrl+Q")
        quit_action.triggered.connect(self.close)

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

        stash_action = repository_menu.addAction("&Stash Changes")
        stash_action.triggered.connect(self._stash)

        pop_stash_action = repository_menu.addAction("Pop &Stash")
        pop_stash_action.triggered.connect(self._pop_stash)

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
        staged_layout.addWidget(self._staged_list)
        self._unstage_btn = QPushButton("Unstage")
        self._unstage_btn.clicked.connect(self._unstage_selected)
        staged_layout.addWidget(self._unstage_btn)
        layout.addWidget(staged_group)

        unstaged_group = QGroupBox("Unstaged Changes")
        unstaged_layout = QVBoxLayout(unstaged_group)
        self._unstaged_list = QListWidget()
        self._unstaged_list.itemSelectionChanged.connect(self._unstaged_selection_changed)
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
        self._untracked_list.itemSelectionChanged.connect(self._untracked_selection_changed)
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

        self._commits_table = QTableWidget()
        self._commits_table.setColumnCount(5)
        self._commits_table.setHorizontalHeaderLabels(
            ["SHA", "Message", "Author", "Date", "Branches"]
        )
        self._commits_table.horizontalHeader().setSectionResizeMode(1, QHeaderView.Stretch)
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
            self._refresh_status()
            self.statusBar().showMessage(f"Opened: {path}")
        else:
            QMessageBox.critical(self, "Error", f"Failed to open repository: {result.error}")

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
                QMessageBox.critical(self, "Error", f"Failed to initialize: {result.error}")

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
            self._commits_table.setItem(row, 1, QTableWidgetItem(commit.message.split("\n")[0]))
            self._commits_table.setItem(row, 2, QTableWidgetItem(commit.author))
            self._commits_table.setItem(row, 3, QTableWidgetItem(str(commit.date.date())))
            self._commits_table.setItem(row, 4, QTableWidgetItem(", ".join(commit.branches)))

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
        paths = [self._unstaged_list.item(i).data(Qt.UserRole)
                 for i in self._unstaged_list.selectedItems()]
        if paths:
            result = self._api.stage_files(paths)
            if result.success:
                self._refresh_status()
            else:
                QMessageBox.warning(self, "Error", f"Failed to stage: {result.error}")

    def _unstage_selected(self) -> None:
        paths = [self._staged_list.item(i).data(Qt.UserRole)
                 for i in self._staged_list.selectedItems()]
        if paths:
            result = self._api.unstage_files(paths)
            if result.success:
                self._refresh_status()
            else:
                QMessageBox.warning(self, "Error", f"Failed to unstage: {result.error}")

    def _track_selected(self) -> None:
        paths = [self._untracked_list.item(i).data(Qt.UserRole)
                 for i in self._untracked_list.selectedItems()]
        if paths:
            result = self._api.stage_files(paths)
            if result.success:
                self._refresh_status()
            else:
                QMessageBox.warning(self, "Error", f"Failed to track: {result.error}")

    def _discard_selected(self) -> None:
        paths = [self._unstaged_list.item(i).data(Qt.UserRole)
                 for i in self._unstaged_list.selectedItems()]
        if paths:
            reply = QMessageBox.question(
                self, "Confirm",
                f"Discard changes to {len(paths)} file(s)?",
                QMessageBox.Yes | QMessageBox.No
            )
            if reply == QMessageBox.Yes:
                result = self._api.discard_changes(paths)
                if result.success:
                    self._refresh_status()
                else:
                    QMessageBox.warning(self, "Error", f"Failed to discard: {result.error}")

    def _ignore_selected(self) -> None:
        QMessageBox.information(self, "Info", "Add to .gitignore (not implemented)")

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
                QMessageBox.warning(self, "Error", f"Failed to create branch: {result.error}")

    def _rename_branch_dialog(self) -> None:
        QMessageBox.information(self, "Info", "Rename branch (not implemented)")

    def _delete_branch_dialog(self) -> None:
        QMessageBox.information(self, "Info", "Delete branch (not implemented)")

    def _merge_dialog(self) -> None:
        QMessageBox.information(self, "Info", "Merge (not implemented)")

    def _rebase_dialog(self) -> None:
        QMessageBox.information(self, "Info", "Rebase (not implemented)")

    def _show_about(self) -> None:
        QMessageBox.about(self, "About GitUI",
                          f"GitUI v{__version__}\n\n"
                          "A powerful GUI alternative for GitHub Desktop.\n\n"
                          "Licensed under GPLv3.")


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