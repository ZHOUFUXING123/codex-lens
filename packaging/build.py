"""Build one installer on its target OS. Run from a clean checkout."""
import os
import platform
import re
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BUILD = ROOT / 'build'
DIST = ROOT / 'dist'
VERSION = (ROOT/'packaging/RELEASE').read_text().strip()
if not re.fullmatch(r'[0-9]+\.[0-9]+\.[0-9]+', VERSION):
    raise ValueError('Invalid version')
DATA = ['desktop.html','desktop.js','app.css','app.js','ledger.svg','LICENSE','NOTICE.md',
        'fingerprint/LICENSE','fingerprint/score.mjs','fingerprint/package.json']
sys.path.insert(0,str(ROOT/'scripts'))
import install_fingerprint
DATA += ['fingerprint/vendor/'+Path(p).name for p in install_fingerprint.FILES+['models.json']]


def run(*cmd, **kwargs):
    subprocess.run(cmd, cwd=ROOT, check=True, **kwargs)


def write(path, content, mode=0o644):
    path.parent.mkdir(parents=True,exist_ok=True)
    path.write_text(content,encoding='utf-8')
    path.chmod(mode)


def deb():
    base = BUILD/'debian'
    base.mkdir()
    dest = base/'usr/share/codex-lens'
    files = DATA + ['launch','desktop.py'] + ['scripts/'+name+'.py' for name in
            ('channels','demo','incremental','ledger','probe')]
    for name in files:
        target = dest/name
        target.parent.mkdir(parents=True,exist_ok=True)
        shutil.copyfile(ROOT/name,target)
        target.chmod(0o755 if name=='launch' else 0o644)
    write(base/'usr/bin/codex-lens','#!/bin/sh\nexec /usr/share/codex-lens/launch "$@"\n',0o755)
    write(base/'usr/share/icons/hicolor/scalable/apps/codex-lens.svg',(ROOT/'ledger.svg').read_text())
    entry = base/'usr/share/applications/codex-lens.desktop'
    write(entry, """[Desktop Entry]
Name=Codex Lens
Comment=Explore local Codex usage by project, session and model
Comment[zh_CN]=按项目、会话和模型查看本机 Codex 用量
Exec=/usr/bin/codex-lens
Icon=codex-lens
Type=Application
Categories=Development;
Terminal=false
StartupWMClass=CodexLens
Actions=Demo;

[Desktop Action Demo]
Name=Explore sample data
Name[zh_CN]=查看演示数据
Exec=/usr/bin/codex-lens --demo
""")
    run('desktop-file-validate',entry)
    write(base/'usr/share/doc/codex-lens/copyright','\n'.join(
        (ROOT/p).read_text() for p in ('LICENSE','NOTICE.md','fingerprint/LICENSE')))
    size = sum((p.stat().st_size+1023)//1024 for p in base.rglob('*') if p.is_file())
    write(base/'DEBIAN/control',f"""Package: codex-lens
Version: {VERSION}
Section: utils
Priority: optional
Architecture: all
Installed-Size: {size}
Maintainer: Codex Lens contributors <ZHOUFUXING123@users.noreply.github.com>
Homepage: https://github.com/ZHOUFUXING123/codex-lens
Depends: python3 (>= 3.11), python3-gi, gir1.2-gtk-3.0, gir1.2-webkit2-4.1, librsvg2-common, zstd
Description: Local Codex token and quota dashboard
 Inspect projects, sessions, models and background activity in a GTK window.
""")
    for p in [base,*base.rglob('*')]:
        if p.is_dir():
            p.chmod(0o755)
    run('dpkg-deb','--root-owner-group','-Zxz','--build',base,DIST/f'codex-lens_{VERSION}_all.deb',
        env={**os.environ,'SOURCE_DATE_EPOCH':'1704067200'})


def native():
    from PIL import Image, ImageDraw
    windows = sys.platform == 'win32'
    icon = BUILD/('lens.ico' if windows else 'lens.icns')
    art = Image.new('RGBA',(1024,1024))
    draw = ImageDraw.Draw(art)
    draw.rounded_rectangle((8,8,1016,1016),264,fill='#111827')
    for x, y, color in [(224,248,'#F8FAFC'), (452,368,'#60A5FA'), (680,176,'#F59E0B')]:
        draw.rounded_rectangle((x,y,x+120,776),60,fill=color)
    art.save(icon)
    args = [sys.executable,'-m','PyInstaller','--noconfirm','--windowed','--onedir',
            '--name','Codex Lens','--icon',icon,'--distpath',BUILD/'app','--specpath',BUILD,
            '--paths',ROOT/'scripts','--collect-all','webview','--collect-all','backports.zstd']
    if not windows:
        args.extend(['--osx-bundle-identifier','io.github.zhoufuxing123.codexlens'])
    for name in DATA:
        args.extend(['--add-data',f'{ROOT/name}:{Path(name).parent}'])
    run(*args,ROOT/'native.py')
    if windows:
        compiler = Path(os.environ['ProgramFiles(x86)'])/'Inno Setup 6/ISCC.exe'
        run(compiler,'/Qp','/DVersion='+VERSION,ROOT/'packaging/windows.iss')
        target = BUILD/'install-test'
        run(DIST/f'Codex-Lens-{VERSION}-Windows-x64.exe','/VERYSILENT','/SUPPRESSMSGBOXES',
            '/NORESTART','/DIR='+str(target),timeout=120)
        try:
            run(target/'Codex Lens.exe','--smoke',timeout=90)
        finally:
            run(target/'unins000.exe','/VERYSILENT','/SUPPRESSMSGBOXES','/NORESTART',timeout=90)
    else:
        arch = {'arm64':'arm64','x86_64':'x64'}[platform.machine()]
        stage = BUILD/'image'
        stage.mkdir()
        app = stage/'Codex Lens.app'
        (BUILD/'app/Codex Lens.app').rename(app)
        run('codesign','--force','--deep','--sign','-',app)
        run('codesign','--verify','--deep','--strict',app)
        (stage/'Applications').symlink_to('/Applications',target_is_directory=True)
        image = DIST/f'Codex-Lens-{VERSION}-macOS-{arch}.dmg'
        run('hdiutil','create','-volname','Codex Lens','-srcfolder',stage,'-format','UDZO',image)
        mount = BUILD/'mounted'
        run('hdiutil','attach',image,'-mountpoint',mount,'-nobrowse','-readonly')
        try:
            run(mount/'Codex Lens.app/Contents/MacOS/Codex Lens','--smoke',timeout=90)
        finally:
            run('hdiutil','detach',mount)


if __name__ == '__main__':
    BUILD.mkdir(exist_ok=True)
    DIST.mkdir(exist_ok=True)
    if sys.platform.startswith('linux'):
        deb()
    elif sys.platform in ('win32','darwin'):
        native()
    else:
        raise SystemExit('Unsupported build platform')
