<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/images/board-dark.png">
    <img src="docs/images/board-light.png" width="100%" alt="Codex Board 任务看板预览。示例对话按 ToDo、Doing、Done 分列，可按项目、主机和运行状态筛选。">
  </picture>
</p>

<p align="center">
  <strong>Codex 桌面端的第三方任务看板</strong><br>
  按项目筛选，拖动分组，点击继续对话。
</p>

<p align="center">
  <a href="https://github.com/Astudentx/codex-board/releases/download/v0.5.0/codex-board-v0.5.0-macos.zip"><img src="docs/images/download-macos.svg" width="130" alt="下载 macOS 版"></a>
  &nbsp;
  <a href="https://github.com/Astudentx/codex-board/releases/download/v0.5.0/codex-board-v0.5.0-windows.zip"><img src="docs/images/download-windows.svg" width="130" alt="下载 Windows 版"></a>
</p>

<p align="center">
  <a href="https://github.com/Astudentx/codex-board/releases/tag/v0.5.0">v0.5.0 发布说明</a> &nbsp;·&nbsp;
  <a href="#常见问题">常见问题</a> &nbsp;·&nbsp;
  <a href="https://github.com/Astudentx/codex-board/issues">反馈问题</a>
</p>

## 快速开始

1. **准备环境**　安装 Python 3.9+ 和 Codex CLI。用同一账号登录 CLI 和 Codex 桌面端。
2. **安装插件**　完整解压 ZIP，在文件夹中运行对应的安装脚本。<br>macOS　`install-macos.command`<br>Windows　`install-windows.cmd`
3. **打开看板**　在 Codex「插件」页打开「Codex 任务看板」。点右上角的同步状态可查看版本。

只用本机就能开始，无需配置服务器。预览图使用示例对话，其中的 `big15` 是可选的 SSH 主机别名。

## 整理对话

| 操作 | 使用方法 |
| --- | --- |
| 查找对话 | 按 <kbd>/</kbd> 搜索标题或项目。点击卡片或按 <kbd>Enter</kbd> 继续对话。 |
| 查看待办 | 点「待我处理」，查看未读、等待输入、异常和手动标记的对话。 |
| 调整分组 | 把卡片从 Doing 拖到 Done，或点「…」选择目标分组。 |
| 跟随项目 | 拖回项目所在列，或在「…」中选择「恢复跟随项目」。 |

**拖到 Done 只会改变分组**，不会终止任务、归档对话或调用模型。收藏、标记和列内排序只保存在看板里。

## 常见问题

<details>
<summary><strong>为什么有些分组不能选？</strong></summary>

看板沿用 Codex 侧栏的分组。第一次使用时，先在侧栏创建你需要的分组，例如 ToDo、Doing、Done。

如果目标分组还没有关联这台主机，在 Codex 侧栏手动将该主机的一条对话移入目标分组，再回到看板点「立即同步」。「待整理」由项目归属决定，不能用它强制移除项目关系。

</details>

<details>
<summary><strong>移动成功后，为什么还显示「侧栏待刷新」？</strong></summary>

主机确认保存后，卡片才会移到新列。如果桌面侧栏仍显示原分组，看板会标记「侧栏待刷新」。两边一致后，标记会自动消失。「立即同步」会重新读取数据，无法强制刷新左栏。

看板打开并可见时，本机约每 3 秒、远程约每 10 秒读取一次。隐藏或关闭后暂停轮询。断线时显示上次的结果，写入超时后只重新读取，不会重复提交。

</details>

<details>
<summary><strong>如何在两台电脑上查看远程对话？</strong></summary>

两台电脑分别显示自己的本地会话。连接同一台远程主机后，可以看到各自账号有权访问的远程对话。本地会话不会通过看板复制到另一台电脑。

v0.5.0 使用固定别名 `big15`。如需远程功能，请将它指向你自己的主机。

1. 配置 OpenSSH，核对主机密钥，并确认 `ssh -o BatchMode=yes big15` 可以连接。远端需要安装并登录 `~/.local/bin/codex`。
2. 在 Codex 的连接设置中启用同一台 SSH 主机，以便点击卡片时直接打开远程对话。
3. 安装器会识别 `~/.ssh/config` 中直接声明的 `Host big15`。通过 `Include` 引入或稍后才配置的主机，可用下方的 `--big15` 命令绑定。

</details>

<details>
<summary><strong>如何检查安装、升级或排查启动问题？</strong></summary>

先用 `codex --version` 检查 CLI 是否可用，并确认它与桌面端使用同一个 Codex 用户目录。然后在解压目录运行对应命令。Windows 请使用原生 PowerShell、Python 和 Codex CLI，避免混用 WSL 的配置。

| 操作 | macOS 终端 | Windows PowerShell |
| --- | --- | --- |
| 检查环境，不安装 | `sh install-macos.command --check` | `.\install-windows.cmd --check` |
| 首次仅绑定本机 | `sh install-macos.command --local-only` | `.\install-windows.cmd --local-only` |
| 添加远程主机 | `sh install-macos.command --big15` | `.\install-windows.cmd --big15` |

- **找不到 CLI**　已安装 npm 时可执行 `npm install -g @openai/codex`。也可在安装前设置 `CODEX_BOARD_CLI` 或 `CODEX_BOARD_SSH`，指定可执行文件的绝对路径。Windows 请选择 `.exe` 文件。
- **升级后仍显示旧版**　下载新版并重新运行安装器。若窗口仍有缓存，请等运行中的任务结束后再重新打开桌面端。
- **找不到入口**　确认插件页已启用「Codex 任务看板」。也可以将以下地址粘贴到浏览器地址栏，交给桌面端打开。

```text
codex://plugins/codex-board@codex-board-local/app/task_board
```

</details>

<details>
<summary><strong>插件会读取和保存哪些数据？</strong></summary>

安装器在当前用户的本地数据目录中注册 `codex-board-local` 插件来源。看板显示未归档对话。它只读访问 Codex 用户目录中的 `.codex-global-state.sqlite` 来匹配侧栏分组。用户主动跨组移动时，通过 `thread/section/move` 更新所属主机的分组，不会改变对话所属的项目。账号与绑定不符时，会暂停显示或拒绝操作。

本机缓存包含标题、项目路径、会话 ID 和分组。请勿把缓存、账号文件或 SSH 密钥附在问题反馈里。

- macOS 默认目录为 `~/.codex/codex-board/state`。自定义 Codex 目录时为 `$CODEX_HOME/codex-board/state`。
- Windows 默认目录为 `%LOCALAPPDATA%\CodexBoard\<配置标识>\state`。

</details>

<details>
<summary><strong>哪些功能经过了测试？</strong></summary>

[双平台自动测试](https://github.com/Astudentx/codex-board/actions/workflows/compatibility.yml) 在 macOS 和 Windows 上使用官方 CLI、临时配置和模拟会话，覆盖安装与重复安装、MCP 初始化、进程通信、分组读写和界面交互。

macOS 已核对真实桌面端与远程会话列表。Windows 的桌面入口、对话跳转和实际 SSH 连接还需在目标电脑上验证。Codex 升级后若侧栏数据结构变化，分组匹配可能需要调整。

在源码目录运行以下命令可复现测试。需要 Python、Node.js 和 Codex CLI。

```sh
python -I -B -X utf8 -m unittest discover -v tests
node tests/ui.cjs
python -I -B -X utf8 tests/smoke_install.py
```

</details>
