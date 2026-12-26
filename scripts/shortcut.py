"""Create a per-user launcher that points at this checkout."""
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def desktop_entry(root):
    if any(c in str(root) for c in '\n\r'):
        raise ValueError('Use a directory without line breaks')
    # Desktop Entry exec arguments pass through two escaping layers.
    arg = str(root / 'launch').replace('%', '%%')
    arg = ''.join(('\\' if c in '\\"$`' else '') + c for c in arg)
    arg = arg.replace('\\', '\\\\')
    icon = str(root / 'ledger.svg').replace('\\', '\\\\')
    return f"""[Desktop Entry]
Type=Application
Name=Codex Lens
Comment=Explore local Codex token usage
Exec="{arg}"
Icon={icon}
StartupWMClass=CodexLens
Terminal=false
Categories=Development;
"""


if __name__ == '__main__':
    home = Path(os.environ.get('XDG_DATA_HOME') or Path.home() / '.local/share')
    destination = home / 'applications/codex-lens.desktop'
    destination.parent.mkdir(parents=True, exist_ok=True)
    if destination.is_symlink():
        raise SystemExit('Refusing to replace a symlink')
    destination.write_text(desktop_entry(ROOT), encoding='utf-8')
    print('Installed', destination)
