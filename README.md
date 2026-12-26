# Codex Lens

[English](README.en.md) · [统计口径](docs/metrics.md) · [贡献指南](CONTRIBUTING.md) · [MIT](LICENSE)

**哪次对话用了这么多 Token？** 在 Windows、Linux 或 macOS 上，从一天的用量峰值追到项目、会话和单轮请求，看看是输入变长了、模型调用变多了，还是后台在做其他工作。

Codex Lens 是独立的社区项目，基于 [Codex Ledger](https://github.com/ctdaniel/codex-ledger) 开发。主看板直接读取本机日志，不启动 HTTP 服务。无需 API Key 即可浏览已有记录。

![演示数据下的 Codex Lens 中文总览，展示四个入口、模型占比和每日用量](docs/overview.png)

*截图来自内置演示模式。会话名、模型分布和额度数字均为虚构。*

## [下载安装包](https://github.com/ZHOUFUXING123/codex-lens/releases/latest)

| 系统 | 在 Assets 中选择 | 安装 |
| --- | --- | --- |
| Windows 10 / 11 x64 | Windows-x64.exe | 双击安装，从开始菜单打开。需要 WebView2 |
| Ubuntu 24.04 / 兼容 Debian 桌面 | _all.deb | 用软件安装器打开，点击安装 |
| Mac（Apple 芯片） | macOS-arm64.dmg | 打开后拖进「应用程序」 |
| Mac（Intel） | macOS-x64.dmg | 打开后拖进「应用程序」 |

Windows 未做发行商签名，Mac 仅本地签名，未公证。系统可能警告或阻止启动。下载包与 SHA256SUMS.txt 在同一页。启动后读取当前用户目录下的 `.codex`，不跨设备同步。Windows 与 WSL 的用户目录各自独立。桌面辅助日志的可用性取决于客户端版本和存放位置。

## Linux 源码运行与演示

适用于 Linux 图形桌面，已在 Ubuntu 上测试。需要 Python 3.11 或更高版本、PyGObject、GTK 3、WebKitGTK 4.1。以下为 Ubuntu 24.04 的安装示例。

```bash
sudo apt install git python3 python3-gi gir1.2-gtk-3.0 gir1.2-webkit2-4.1 zstd
git clone https://github.com/ZHOUFUXING123/codex-lens.git
cd codex-lens
./launch --demo
```

演示模式只生成样例，不扫描你的 Codex 会话，也不允许发送抽检请求。下载 ZIP 后如果启动器没有执行权限，可以用 `sh launch --demo`。

## 查看自己的用量

```bash
./launch
```

默认读取 `~/.codex`，也可以用 `CODEX_HOME=/path/to/codex ./launch`。切换数据目录前先关掉已有的普通窗口。首次建立索引可能需要一些时间，刷新时只解析新增或变化的文件。

| 入口 | 可以查什么 |
| --- | --- |
| 用量总览 | 日期趋势、活跃会话、模型占比和最近一次可用的账户额度快照 |
| 任务分析 | 会话排行、项目用量、任务分布。点击会话可查看每轮请求次数、子 Agent 用量和耗时 |
| 模型用量 | 区分请求直接标记与上下文推定。标题、摘要等后台辅助和 Auto Review 单独列出 |
| 降智检测 | 对照设置型号、实际记录和改路事件。可选的数字抽检只提供统计线索 |

**试一次定位用量峰值。** 在总览找到柱状图最高的一天，用「自定义」把起止日期选成同一天。进入「任务分析 → 会话排行」，打开排在最前的会话，展开逐轮用量。如果某轮占比很高，先看调用次数，再结合输入峰值和缓存复用判断原因。

按 `F5` 或 `Ctrl+R` 刷新，`Ctrl +`、`Ctrl −` 和 `Ctrl+0` 调整缩放，`Ctrl+W` 关闭。界面支持中文和英文。

可选的 `python3 scripts/shortcut.py` 会在当前用户的应用菜单创建 Codex Lens 入口，指向当前源码目录。移动项目后重新执行即可。它不会修改桌面收藏顺序。

## 哪些数字可以相加？

- 原始 Token 包括输入和输出，缓存输入已经包含在输入里。子 Agent 的「其中」用量已经归入主任务。
- 账户额度来自日志中的快照，独立于日期、项目和模型筛选。百分比缺失或已过期时，面板不会按 Token 猜测扣费。
- 自动安全审核单列。使用 ChatGPT 账户登录时，[OpenAI 说明该审核不占套餐额度](https://help.openai.com/en/articles/11369540-using-codex-with-your-chatgpt-plan)。后台辅助也单独列示，是否计费不能从这些日志确定。
- 本地记录只覆盖设备上留存的日志。详见[统计口径与局限](docs/metrics.md)。

## 可选的数字指纹抽检

本地型号核对默认可用。数字评分另需 Node.js 24。安装包已带评分数据，安装 Node 后重启应用即可。仅源码用户需要执行以下命令。

```bash
python3 scripts/install_fingerprint.py
```

脚本从 npm 下载固定版本的 lmfpd，校验 SHA-256 后仅提取评分组件和数据。粘贴已有数字可离线评分。主动点击「发起 3 次抽检」会通过已登录的 Codex CLI 发送三道固定数字题，**会占用额度**。不附带当前对话，不定时发送，不自动重试。需要 CLI 支持临时会话、只读沙箱和忽略用户配置。演示模式和自定义 `CODEX_HOME` 下禁用联网抽检。

库内匹配度不能证明真实模型身份、推理能力或服务端分配的算力。抽检结果和原对话相互独立。

## 隐私、许可与致谢

会话标题和项目目录末级名称可能出现在界面与导出图片里。分享前请检查。索引保存在 `~/.cache/codex-lens/`，缩放设置保存在 `~/.config/codex-lens/`，支持 XDG 目录。关闭应用后可以删除该索引，下次启动会重新生成。请勿上传原始日志、个人缓存或认证文件。

采用 [MIT 许可证](LICENSE)。感谢 Codex Ledger、Dubias 和 Astra Take Me Away。代码来源、版本与许可见[第三方说明](NOTICE.md)。本项目与 OpenAI 无隶属关系。
