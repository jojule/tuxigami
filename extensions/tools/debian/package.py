"""Build one legacy Debian companion in an isolated ARM64 container."""
from hashlib import sha256
from pathlib import Path
import os
import re
import shutil
import subprocess
import tarfile
import tempfile

ROOT = Path(__file__).resolve().parents[2]


def package(stage, recipe, component, version):
    if not re.fullmatch(r'[0-9]+(?:\.[0-9]+){2}-[0-9]+', version):
        raise ValueError('Expected a numeric version including revision')
    name = 'tuxigami-extensions-voice' if component == 'voice' else f'tuxigami-{component}'
    name = f'{name}_{version}_arm64.deb'
    for path in (recipe, ROOT/'LICENSE', ROOT/'protocol/query.h', ROOT/'tools/debian/launcher.h',
                 ROOT/'tools/debian/build.sh'):
        shutil.copyfile(path, stage/path.name)
    image = os.environ.get('EXTENSIONS_BUILDER', 'tuxigami-voice-rust:local')
    with tempfile.TemporaryFile() as stream, tempfile.TemporaryFile() as result:
        with tarfile.open(fileobj=stream, mode='w') as tar:
            tar.add(stage, arcname='.')
        stream.seek(0)
        subprocess.run(['docker', 'run', '--rm', '--network=none', '--pull=never',
                        '--platform=linux/arm64', '-i', '-e', 'VERSION='+version,
                        '-e', 'COMPONENT='+component, image, 'bash', '-ec',
                        'mkdir /build && cd /build && tar xf - && bash build.sh'],
                       stdin=stream, stdout=result, check=True)
        result.seek(0)
        data = result.read()
    if not data.startswith(b'!<arch>\n'):
        raise ValueError('Missing Debian archive')
    out = ROOT/'.local/packages'
    out.mkdir(parents=True, exist_ok=True)
    (out/name).write_bytes(data)
    print(sha256(data).hexdigest(), name)
