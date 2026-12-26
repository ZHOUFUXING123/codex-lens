# Privacy and security

Codex Lens reads local Codex records. It can display conversation titles, project folder names, timestamps and usage figures. Treat exports and the local index as private. The JSON output of `scripts/incremental.py --json` includes identifying metadata. Never attach it to an issue.

The dashboard uses an ephemeral WebKit context and an in-memory resource scheme. Normal operation requires no web service. The optional fingerprint installer contacts npm. Live numeric sampling invokes the signed-in Codex CLI only on request. The CLI uses its own authentication and service connection. Closing Lens cannot retract requests already dispatched.

Use synthetic inputs for bug reports. For sensitive findings, use GitHub private vulnerability reporting if available. Otherwise open a minimal issue requesting a private contact method without posting sensitive details, personal data or reproduction logs.
