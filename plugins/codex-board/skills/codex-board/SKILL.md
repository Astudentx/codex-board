---
name: codex-board
description: 在 macOS 或原生 Windows 的 Codex 桌面端打开、刷新或检查个人任务看板，查看本机与已绑定的 big15 会话和分组。用于用户明确要求打开或刷新任务看板。
---

## 打开或刷新

调用本地 codex-board 的 task_board，参数为空对象。工具暂未加载时提供 [打开任务看板](codex://plugins/codex-board@codex-board-local/app/task_board)。点击卡片或按 Enter 打开对应主机上的原对话。「…」可以查看详情、选择分组或设置标记。打开远程对话需要桌面端已连接 big15。

打开期间自动只读查询，隐藏后暂停。右上角显示同步状态，点击可查看版本和主机详情。「立即同步」只重读数据。远端断开时保留缓存，不要把缓存当作实时结果。状态未知不能判定为已完成。不要显示登录信息或上传会话记录。旧的独立 HTML 是离线预览。

## 分组

只有用户主动跨列拖动或在详情里选择分组，应用才提交该会话的主机分组变更。拖回项目所在列或点「恢复跟随项目」解除单独分组。待整理由项目归属决定。排序、收藏和待处理标记只在看板保存。

「侧栏待刷新」表示主机与桌面侧栏分组记录有差异，等记录一致后自动消失。写入超时只读回结果，禁止自动重放。移动不调用模型、不发送消息、不改项目或会话内容、不写桌面数据库。

## 安装和绑定

使用版本包自带的 install-windows.cmd 或 install-macos.command 安装。要求原生 Python 3.9+、Codex CLI、已登录的桌面端。运行安装脚本并附加 --check 会只读检查。首次未连接 big15 时可先同步本机，配置好 SSH 别名后使用 --big15 再运行安装器。安装时会保留旧版 Mac 的分组核对信息。账号变化时暂停展示，不能用其他账号的缓存替代。

仅在用户明确要求重新核对分组时执行以下操作。先确认设备与账号范围。通过 Codex 的 list_threads 读取 recent 中自定义分组 ID，按 local 和 remote-ssh-discovered:big15 分别读取 history 的未归档列表，limit 50，直至 nextCursor 为空。只记录 ID 到 projectId 或 null 的映射。任一已绑定主机读取失败都保留原配置。

用插件的 runtime.PRIVATE 定位本机私有目录，写入 desktop.private.json，格式为 `{"sections":["自定义分组 ID"],"本机":{"会话 ID":"项目 ID"},"big15":{"会话 ID":null}}`。只绑定本机时省略远端字段。在 macOS 将权限限制为 600，在 Windows 保留当前用户的本地应用数据权限。用安装插件所用的 Python 执行 `python -I -B -X utf8 bind.py`。仅在校验通过后保存配置。不要将校准文件放入代码或发布包。
