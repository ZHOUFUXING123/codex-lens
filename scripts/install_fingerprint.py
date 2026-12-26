"""Install only the optional offline scoring assets from a verified npm archive."""
import hashlib
import io
import json
import os
from pathlib import Path
import tarfile
import tempfile
import urllib.request

VERSION = '0.0.1798136798414'
URL = f'https://registry.npmjs.org/lmfpd/-/lmfpd-{VERSION}.tgz'
SHA256 = '085fd98cc5b317bb53a761e46e1d49bfd6d5d64dcc5b9de06c4dcf199220bdc3'
DEST = Path(__file__).resolve().parents[1] / 'fingerprint' / 'vendor'
FILES = ['bin/fpd-gbqws3kn.js', 'bin/fpd-r7exp63t.js', 'bin/fpd-v7qh6e8w.js',
         'data/shared_detector.bin', 'LICENSE']


def install(data, dest=DEST):
    if hashlib.sha256(data).hexdigest() != SHA256:
        raise ValueError('Unexpected lmfpd archive. No files installed.')
    dest.mkdir(parents=True, exist_ok=True)
    with tarfile.open(fileobj=io.BytesIO(data), mode='r:gz') as tar:
        contents = {Path(f).name: tar.extractfile('package/' + f).read() for f in FILES}
        bank = json.load(tar.extractfile('package/data/unified_bank.json'))
        keys = ('id', 'display_name', 'family', 'family_name', 'response_count')
        index = {'built_at': bank['built_at'], 'models': [
            {k: model[k] for k in keys} for model in bank['models']]}
        contents['models.json'] = json.dumps(index).encode()
    with tempfile.TemporaryDirectory(dir=dest) as tmp:
        for name, data in contents.items():
            file = Path(tmp) / name
            file.write_bytes(data)
            file.replace(dest / name)


if __name__ == '__main__':
    os.umask(0o077)
    with urllib.request.urlopen(URL, timeout=45) as response:
        install(response.read(12 * 1024 * 1024))
    print(f'Installed lmfpd {VERSION}. Restart Codex Lens to enable scoring.')
