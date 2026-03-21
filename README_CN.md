# GitUI

GitHub Desktop 的强大 GUI 替代方案，提供 CLI、GUI 和 Web 三种界面。

## 项目背景

GitUI 旨在提供一个全面的、跨平台的 git 管理工具，在功能上与 GitHub Desktop 相媲美，同时通过多种界面选项提供更大的灵活性。虽然 GitHub Desktop 是一个优秀的工具，但它存在一些局限性：主要针对 GitHub 集成设计，缺少高级 git 操作，并且不提供用于远程管理的 Web 界面。GitUI 通过实现三套完整的界面来解决这些问题：用于脚本和自动化的命令行界面、使用 PySide6 构建的可视化仓库管理原生 GUI，以及用于远程访问和团队协作的 Web 界面。该项目利用强大的 GitPython 库提供健壮的 git 操作，同时在所有界面中保持清晰、直观的用户体验。

## 应用场景

GitUI 在软件开发生命周期中服务于多种用例。个人开发者可以使用 GUI 界面进行日常 git 操作，如提交、分支和合并，并可视化查看差异和文件暂存。在 CI/CD 环境中工作的团队可以从 CLI 界面受益，用于脚本和流水线中的自动化 git 操作。远程开发场景，如在云服务器上管理仓库或通过基于浏览器的 IDE 进行开发，由 Web 界面支持，该界面可通过任何现代浏览器提供完整的 git 功能。OpenAI function-calling 工具集成使 AI 助手能够执行 git 操作，非常适合构建 AI 驱动开发工具的开发者。教育机构可以使用 GitUI 教授 git 概念，其可视化界面实时显示仓库状态。

## 兼容硬件

GitUI 设计为在最小硬件配置上运行，同时提供响应迅速的性能。CLI 界面仅需终端，可在仅有 256MB RAM 的嵌入式系统上运行。GUI 界面基于 PySide6（Qt）构建，需要图形环境，对于大型仓库的流畅操作建议 2GB RAM。Web 界面客户端要求极低——任何支持 JavaScript 的现代浏览器——服务器组件可在具有 1GB RAM 的标准云实例上运行。任何界面都不需要 GPU 加速。对于包含数千个文件或大量提交历史的仓库，建议 4GB RAM 以获得最佳性能。存储需求取决于仓库大小，但 GitUI 本身占用不到 50MB 磁盘空间。

## 操作系统

GitUI 支持所有可用 Python 3.9+ 的主流操作系统。Windows 10 及更高版本完全受支持，GUI 界面使用原生 Windows 样式。macOS 10.15（Catalina）及更高版本受支持，GUI 具有 macOS 原生外观。支持 glibc 2.28+ 的 Linux 发行版，包括 Ubuntu 18.04+、Debian 10+、Fedora 30+ 和 Arch Linux。CLI 界面可在任何终端环境中工作，包括 Windows 上的 WSL。Web 界面可从任何具有现代 Web 浏览器的操作系统访问，非常适合混合操作系统团队环境。BSD 系统未经官方测试，但可能在 Python 支持下工作。

## 依赖环境

GitUI 需要 Python 3.9 或更高版本。核心依赖包括用于 GUI 界面的 PySide6（6.5.0+），提供具有出色跨平台兼容性的原生 Qt 小部件。GitPython（3.1.0+）通过 Pythonic API 处理所有 git 操作。Flask（2.3.0+）为 Web 界面提供 REST API 端点。Click（8.1.0+）提供具有丰富格式支持的 CLI 框架。Rich（13.0.0+）支持带有颜色和表格的美观终端输出。增强功能的可选依赖包括用于提交历史可视化的 pyqtgraph、用于文件系统监控的 watchdog 和用于日期解析的 python-dateutil。开发依赖包括用于测试的 pytest、用于代码检查的 ruff 和用于类型检查的 mypy。

## 安装过程

使用 pip 安装 GitUI 获取最新稳定版本。首先创建虚拟环境以隔离依赖：`python -m venv .venv && source .venv/bin/activate`。然后安装 GitUI：`pip install gitui`。开发安装请克隆仓库并以可编辑模式安装：`git clone https://github.com/cycleuser/GitUI.git && cd GitUI && pip install -e ".[dev]"`。在 Linux 上，可能需要安装 Qt 依赖：Ubuntu/Debian 需要 `libqt6gui6`，Fedora 需要 `qt6-qtbase-gui`。在 macOS 上，Homebrew 可以安装 Python 和依赖。在 Windows 上，pip 安装包含所有必要依赖。安装后，使用 `gitui --version` 验证。

## 使用方法

GitUI 提供三种界面模式。运行不带参数的 `gitui` 或显式使用 `gitui gui` 启动 GUI。GUI 打开后，侧边栏显示分支、远程、标签和存储。中央面板显示带有暂存区的文件更改，右侧面板显示差异。使用快捷键 Ctrl+N 创建新分支，Ctrl+P 推送，F5 刷新。

CLI 使用方式：`gitui status` 显示仓库状态，`gitui commit -m "消息"` 创建提交，`gitui branch` 列出分支，`gitui log --oneline` 显示历史。统一标志包括 `-V` 显示版本，`-v` 详细输出，`-o` 输出文件，`--json` JSON 输出，`-q` 静默模式。

Web 界面运行 `gitui web --port 5000` 并在浏览器打开 `http://localhost:5000`。Web 界面提供与 GUI 相同的功能，具有响应式设计支持移动设备。

## 运行截图

| GUI 界面 | Web 界面 |
|:--------:|:--------:|
| ![GUI](images/gui.png) | ![Web](images/web.png) |

## 授权协议

GitUI 采用 GNU 通用公共许可证 v3.0（GPL-3.0）授权。这意味着您可以自由使用、修改和分发本软件，但任何衍生作品也必须在 GPL-3.0 下授权。完整许可证文本请参见 [LICENSE](LICENSE) 文件。