# Codex 任务看板 · v0.5.0

在 macOS 和原生 Windows 的 Codex 桌面端查看本机、big15 的未归档会话。点卡片直达原对话，跨列拖动更新单条会话的分组。看板通过本机 Codex CLI 和可选的 OpenSSH 工作，无需常驻 Web 服务。

## 安装

从 [v0.5.0 发布页](https://github.com/Astudentx/codex-board/releases/tag/v0.5.0) 下载对应系统的 ZIP，**先完整解压**。两个安装包使用同一套代码。

1. 在这台电脑打开 Codex 桌面端并登录。安装适用于本机的 Python 3.9 或更新版本及 Codex CLI。在终端执行 `codex --version`，确认 CLI 与桌面端使用同一账户和 Codex 用户目录。可通过官方安装方式或 `npm install -g @openai/codex` 获取 CLI。
2. **Windows** 下双击 `install-windows.cmd`。使用原生 Windows 版 Python、Codex CLI 和 OpenSSH。在 Windows 中直接解压运行，避免将本地配置与 WSL 中的独立环境混用。
3. **macOS** 下打开 `install-macos.command`。也可在解压目录下的终端执行 `sh install-macos.command`。
4. 在 Codex 的插件页打开「Codex 任务看板」，或使用 [打开任务看板](codex://plugins/codex-board@codex-board-local/app/task_board)。点看板右上角的同步状态可看到版本号。旧窗口可能缓存上一版，等运行中的任务结束后再重新打开应用。

新安装会将插件复制到当前用户的本地数据目录并注册到 Codex。只添加 `codex-board-local` 这一个来源。原来从 Mac 开发目录安装的版本继续使用该目录。重复运行同一安装器可升级。无需复制另一台电脑的 .live、SSH 密钥、数据库或聊天记录。

## 连接 big15

先在本机 SSH 配置中设置主机别名 `big15`，核对主机密钥并确认 `ssh -o BatchMode=yes big15` 能正常连接。远端需要已登录的 `~/.local/bin/codex`。在 Codex 连接设置中启用同一 SSH 主机，才能从卡片跳转远程对话。

安装时会检查已有绑定和 SSH 配置中的明确别名。没有 big15 时仍可使用本机。使用 Include 或稍后配置连接时，在解压目录运行下方对应命令。

| 操作 | Windows PowerShell | macOS 终端 |
|---|---|---|
| 检查环境，不安装 | `.\install-windows.cmd --check` | `sh install-macos.command --check` |
| 添加或检查 big15 | `.\install-windows.cmd --big15` | `sh install-macos.command --big15` |
| 首次只绑定本机 | `.\install-windows.cmd --local-only` | `sh install-macos.command --local-only` |

找不到可执行文件时，可在运行安装器前通过环境变量 `CODEX_BOARD_CLI` 和 `CODEX_BOARD_SSH` 指定绝对路径。Windows 请选择真正的 .exe 文件。SSH 连接始终验证主机密钥。切换账号后若绑定不符，会停止展示或拒绝操作。

## 分组和同步

- 看板可见时，本机约每 3 秒、big15 约每 10 秒读取一次。断线时会标明离线。隐藏或关闭后暂停轮询。
- 跨列拖动、在「…」选择分组时，插件通过 `thread/section/move` 写入该对话所属的主机。确认后移动卡片。操作不发消息、不调用模型、不改项目、不归档对话。超时后只重读，不自动重复写入。
- **侧栏待刷新** 表示主机和桌面分组记录暂时不一致。两边一致后提示自动消失。「立即同步」只重读数据，无法强制刷新 Codex 左栏。
- 首次使用前，在 Codex 左栏建立所需分组。只有桌面端已为该主机关联的分组可以作为写入目标。若目标不可用，可先在 Codex 里手动移入一条该主机的对话。拖回项目所在列或选择「恢复跟随项目」可解除单独分组。「待整理」由项目归属决定。
- 两台电脑的本地会话分别来自各自的 Codex 环境。两边可连接同一 big15，具体可见性取决于登录账号、权限和各自的分组映射。收藏、标记、列内排序留在当前看板。

## 数据范围与验证

桌面分组读取依赖 Codex 用户目录中的 `.codex-global-state.sqlite` 及对应设置结构。仅以只读方式访问。桌面端升级导致格式变化时需重新验证。缓存含标题、项目路径、会话 ID 和分组，保存在 macOS 的 `$CODEX_HOME/codex-board/state`（默认 `~/.codex/codex-board/state`）或 Windows 的 `%LOCALAPPDATA%\CodexBoard\<配置标识>\state`。不要分享这些文件。

[双平台自动测试](https://github.com/Astudentx/codex-board/actions/workflows/compatibility.yml) 使用一次性配置、合成会话和官方 CLI，覆盖安装、重复安装、MCP 初始化、系统管道、分组读写及界面事件。自动测试不登录个人桌面账号。真实桌面端的入口、链接跳转和远端连接需要在目标设备核对。

开发测试可运行 `python -I -B -X utf8 -m unittest discover -v tests`、`node tests/ui.cjs` 和 `python -I -B -X utf8 tests/smoke_install.py`。
