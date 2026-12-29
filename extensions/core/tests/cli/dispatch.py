"""Check CLI boundaries in a staging directory without real credentials."""
from pathlib import Path
from shutil import copy
from subprocess import PIPE, run
from tempfile import TemporaryDirectory
import os
import select

with TemporaryDirectory() as directory:
    base = Path(directory)
    copy(Path(__file__).resolve().parents[2]/'cli/tuxigami', base)
    (base/'version').write_text('1.1.0-1\n')
    work = base/'untrusted'
    work.mkdir()
    for name in ['device', 'credentials']:
        (work/(name+'.py')).write_text('raise RuntimeError("untrusted import")')

    def check(cmd, *args, output=None, error=None):
        p = run([base/cmd, *args], env={**os.environ, 'PYTHONPATH': str(work)}, cwd=work,
                input='', capture_output=True, text=True, timeout=5)
        assert p.returncode == (1 if error else 0), (args, p)
        if output:
            assert output in p.stdout, p
        if error:
            assert not p.stdout and error in p.stderr, p

    check('tuxigami', '--version', output='1.1.0-1')
    check('tuxigami', 'ssh', 'list', error='unavailable')
    (base/'credentials.py').write_text('import sys\ndef main(): print("credential route", *sys.argv[1:])\n')
    check('tuxigami', 'keyring', 'status', output='credential route keyring status')
    check('tuxigami', 'help', 'gpg', output='link PUBLIC_CERTIFICATE')
    check('tuxigami', 'gpg', 'link', 'public.asc', output='credential route gpg link public.asc')
    check('tuxigami', 'help', 'ssh', output='Usage: tuxigami ssh')
    check('tuxigami', 'help', 'run', '--secret', error='Usage:')
    check('tuxigami', 'copy', error='Unknown command')
    (base/'device.py').write_text('HELP = "Device tools"\ndef main(args): print("device route", *args)\n')
    check('tuxigami', '--help', output='Device tools')
    check('tuxigami', 'help', 'browser', output='device route browser --help')
    check('tuxigami', 'copy', output='device route copy')
    for name in ['git-credential-tuxigami', 'tuxigami-askpass', 'tuxigami-card']:
        (base/name).symlink_to('tuxigami')
        check(name, 'copy', output='credential route copy')

    # Exercise the actual launcher and password command with a synthetic bridge.
    backend = Path(__file__).resolve().parents[2]/'secrets/credentials.py'
    if backend.is_file():
        copy(backend, base/'backend.py')
        (base/'credentials.py').write_text("""import backend, sys
def request(op, *, label):
    assert op == 'password' and not sys.stdout.isatty()
    if label == 'denied.invalid':
        raise PermissionError('private reason')
    assert label == 'foo'
    return b'dummy'
backend.request = request
main = backend.main
""")
        password = [base/'tuxigami', 'password', 'request']
        master, terminal = os.openpty()
        try:
            p = run([*password, 'foo'], input='', stdout=terminal, stderr=PIPE, text=True, timeout=5)
            assert p.returncode == 1 and 'Pipe' in p.stderr and 'terminal' in p.stderr, p
            assert 'Settings' not in p.stderr and not select.select([master], [], [], 0)[0], p
        finally:
            os.close(terminal)
            os.close(master)
        p = run([*password, 'foo'], input='', capture_output=True, text=True, timeout=5)
        assert p.returncode == 0 and p.stdout == 'dummy\n' and not p.stderr, p
        p = run([*password, 'denied.invalid'], input='', capture_output=True, text=True, timeout=5)
        assert p.returncode == 1 and not p.stdout and 'Keyring request declined' in p.stderr, p
        assert 'private reason' not in p.stderr, p
    assert not (base/'__pycache__').exists()
print('PASS isolated imports, offline help, command and credential helper dispatch')
