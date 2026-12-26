## 下载与安装 · Downloads

从页面下方的 **Assets** 选择一份安装包。只看本机用量无需安装开发工具、输入 API Key 或打开终端。

| 系统 | 下载文件 | 安装方式 |
| --- | --- | --- |
| Windows 10 / 11 x64 | `Windows-x64.exe` | 双击安装，开始菜单打开 Codex Lens。需要 Microsoft Edge WebView2 Runtime |
| Ubuntu 24.04 / 兼容的 Debian 桌面 | `_all.deb` | 用软件安装器打开，点击安装。首次可能需联网获取 GTK 和 WebKit 依赖 |
| Mac · Apple 芯片（M 系列） | `macOS-arm64.dmg` | 打开磁盘映像，把 Codex Lens 拖入 Applications |
| Mac · Intel | `macOS-x64.dmg` | 安装方式同上。在「关于本机」中确认芯片 |

Windows 安装程序未做发行商签名，Mac 应用仅本地签名，未经 Apple 公证。系统可能警告或阻止启动。可用 SHA256SUMS.txt 核对下载文件。请遵守设备安全策略。

打开后，从「用量总览」定位高峰，再进「任务分析」点开会话查看逐轮用量。「模型用量」单列后台辅助和自动审核。账户额度使用已有日志快照，未记录的消耗不会按 Token 猜测。程序默认读取本用户的 `.codex`，不会自动发起模型请求。数字抽检可选，需要 Node.js 24。主动发送三次抽检还需要已登录的 Codex CLI，会使用额度。

**English** — Pick the installer for your system under Assets. Run the Windows setup with WebView2 installed, open the Debian package in Software Install, or drag the Mac app to Applications. Windows is unsigned and macOS is ad-hoc signed without notarization. OS security policy may prevent launch. The local dashboard needs no API key. Only optional numeric scoring needs Node.js 24. Live checks also require a signed-in Codex CLI and consume quota.
