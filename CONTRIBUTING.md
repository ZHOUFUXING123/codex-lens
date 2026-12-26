# Contributing

Run the checks from the repository root. The smoke test opens a minimized GTK window, uses synthetic data, exercises the four navigation groups, then refreshes with the project view selected. It needs a graphical session.

```bash
python3 -B -m unittest discover -s tests
node --check app.js
node --check desktop.js
./launch --smoke
```

The scorer integration test is skipped without the optional detector and Node.js. The CLI protocol test runs against a temporary fake executable. Do not send live probes in tests.

- The window and in-memory resource handler live in `desktop.py`. Edit the JS, HTML and CSS files directly. No frontend build is required.
- The desktop scan starts in `scripts/incremental.py`. Use `scripts/channels.py` for separate accounting and `scripts/demo.py` for synthetic fixtures.
- Keep Chinese and English labels aligned. Check both light and dark themes.
- For counting changes, include a minimal synthetic case and expected totals. Cover a second scan as well as a cold scan.
- Keep private traces, caches, credentials and real session titles out of commits and issue reports.
