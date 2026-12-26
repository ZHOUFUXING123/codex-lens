# Codex Lens

[简体中文](README.md) · [Contributing](CONTRIBUTING.md) · [MIT license](LICENSE)

Find the turn behind a spike in Codex usage. This desktop dashboard groups local token records by project, session, turn and model. It keeps account snapshots, background work and automatic safety reviews separate. The dashboard uses the system webview without a local HTTP server.

![Codex Lens overview showing synthetic data in Chinese](docs/overview.png)

*The screenshot uses the built-in demo. Both English and Simplified Chinese are available.*

## [Download desktop installers](https://github.com/ZHOUFUXING123/codex-lens/releases/latest)

Choose Windows x64 setup (.exe, WebView2 required), the Ubuntu 24.04 / Debian-compatible desktop package (.deb), or a macOS disk image (.dmg, arm64 for Apple silicon or x64 for Intel). Open setup, use Software Install, or drag the app to Applications respectively. Windows is unsigned and macOS is ad-hoc signed without notarization. Your system may block launch. SHA256SUMS.txt accompanies the installers.

Lens reads .codex under the current user's home folder. WSL and Windows use separate homes. Background logs depend on client version and location.

## Run from source on Linux

Requires a graphical Linux desktop, Python 3.11+, PyGObject, GTK 3 and WebKitGTK 4.1. Install zstd to read compressed history. The commands below target Ubuntu 24.04.

```bash
sudo apt install git python3 python3-gi gir1.2-gtk-3.0 gir1.2-webkit2-4.1 zstd
git clone https://github.com/ZHOUFUXING123/codex-lens.git
cd codex-lens
./launch --demo
```

The demo uses synthetic records, skips your sessions and disables live probes. Run `./launch` for local records. If a ZIP extraction loses the executable bit, use `sh launch`. The default input is `~/.codex`. To switch, close the live window first and run `CODEX_HOME=/path/to/codex ./launch`.

Run `python3 scripts/shortcut.py` to create a per-user launcher pointing to the current checkout. Run it again if you move the folder. Use F5 to refresh, Ctrl +/−/0 to zoom and Ctrl+W to close.

## Find an expensive turn

1. **Overview** shows daily trends and the latest available account snapshot. Set a custom date range around a spike.
2. **Tasks** ranks sessions and groups projects. Open a session to inspect turn totals, request counts and subagent work. Elapsed time includes tools and waiting.
3. **Model usage** separates request labels from inferred models. Background titles, descriptions, summaries and Auto Review have their own views.
4. **Model check** compares selected and reported models and flags explicit reroutes. Missing evidence stays unknown.

Cached input is already part of input. Attributed subagent tokens are already part of the task total. Account snapshots are independent of filters. Raw tokens cannot establish subscription charges. [OpenAI exempts automatic safety checks with ChatGPT sign-in](https://help.openai.com/en/articles/11369540-using-codex-with-your-chatgpt-plan). The logs do not establish an exemption for title or summary generation.

## Optional fingerprint scoring

Install Node.js 24. Installers already include scoring data. For source checkouts, run `python3 scripts/install_fingerprint.py`, then restart Lens. The installer checks the pinned npm archive against a SHA-256 digest before extracting the required lmfpd assets. Pasted samples are scored locally.

**Send 3 probes** uses a signed-in Codex CLI and consumes quota. It sends three fixed numeric prompts in separate ephemeral, read-only sessions without the current conversation. No automatic probes or application retries. This requires CLI support for ignoring user configuration. Probing is disabled in demo mode and when CODEX_HOME is explicitly set. Similarity within a reference bank cannot authenticate a model or measure reasoning quality.

## Privacy and credits

Lens reads local session metadata and usage events. The first scan builds a private index. Later scans reuse unchanged files and process appended lines. Close Lens before clearing `~/.cache/codex-lens/`. Preferences live in `~/.config/codex-lens/`. XDG overrides are supported. Review screenshots and exports for session titles and project names before sharing.

Based on [Codex Ledger](https://github.com/ctdaniel/codex-ledger). See [third-party notices](NOTICE.md) and [security guidance](SECURITY.md). Independent community software, unaffiliated with OpenAI.
