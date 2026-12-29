"""Check the installed dispatch layer independently from UIKit and the mailbox."""
import io
from contextlib import chdir, redirect_stdout
from pathlib import Path
import sys
from unittest.mock import patch
from tempfile import TemporaryDirectory

sys.path.insert(0, '/usr/lib/tuxigami/keyring')
import device


def check(args, request, stdin=b'', content=b''):
    output = io.BytesIO()
    with patch.object(device, 'send', return_value=b'\0ok\n') as send, \
            patch.object(sys, 'stdin', io.TextIOWrapper(io.BytesIO(stdin))), \
            patch.object(sys, 'stdout', io.TextIOWrapper(output)):
        device.main(args)
        send.assert_called_once_with(request, content)
        assert output.getvalue() == b'\0ok\n'


for cmd in ('paste', 'photo', 'scan', 'folders', 'connect', 'ports'):
    check([cmd], dict(op=cmd))
for cmd in ('suspend', 'halt'):
    with patch.object(device, 'console_slot', return_value=8):
        check([cmd], dict(op=cmd, slot=8))
    for args, slot in (([cmd], None), ([cmd, 'another-disk'], 0), ([cmd, '--force'], 0)):
        with patch.object(device, 'console_slot', return_value=slot), patch.object(device, 'send') as send, \
                patch.object(sys, 'stderr', io.StringIO()):
            try:
                device.main(args)
            except SystemExit as error:
                assert error.code == 2
            else:
                raise AssertionError(args)
            send.assert_not_called()
check(['paste', '--image'], dict(op='pasteImage'))
check(['pick', '--photo'], dict(op='pick'))
for cmd in ('share', 'copy', 'qr'):
    check([cmd], dict(op=cmd, text=' ☃\n'), ' ☃\n'.encode())
for cmd in ('open', 'safari', 'share'):
    check([cmd, 'https://example.org'], dict(op=cmd, url='https://example.org'))
for cmd in ('open', 'share', 'save', 'preview', 'print'):
    check([cmd, '--name', 'A B.pdf', '-'], dict(op=cmd, files=[dict(name='A B.pdf', size=3)]),
          b'\0\xff\n', b'\0\xff\n')
check(['mail', 'a', 'b', '-s', 'Hello', '-cc', 'c', '--cc', 'd', '--bcc', 'e'],
      dict(op='mail', to=['a', 'b'], subject='Hello', cc=['c', 'd'], bcc=['e'], text='Hi'), b'Hi')
with TemporaryDirectory() as directory, chdir(directory), redirect_stdout(io.StringIO()) as out, \
        patch.object(sys.stdout, 'isatty', return_value=True), patch.object(device, 'send') as send:
    send.return_value = b'\xff\xd8image\xff\xd9'
    device.main(['photo'])
    device.main(['photo'])
    paths = [Path(line) for line in out.getvalue().splitlines()]
    assert len(set(paths)) == 2
    assert all(p.parent == Path('.') and p.suffix == '.jpg' and p.read_bytes() == send.return_value
               and p.stat().st_mode & 0o077 == 0 for p in paths)
    send.side_effect = SystemExit(130)
    try:
        device.main(['photo'])
    except SystemExit as error:
        assert error.code == 130
    else:
        raise AssertionError('photo cancellation ignored')
    assert set(Path('.').iterdir()) == set(paths)

for args in (['scan'], ['pick', '--photo'], ['paste', '--image']):
    with patch.object(sys.stdout, 'isatty', return_value=True), patch.object(sys, 'stderr', io.StringIO()):
        try:
            device.main(args)
        except SystemExit as error:
            assert error.code == 2
        else:
            raise AssertionError('binary data accepted on terminal')

# Outside a console, fail locally without launching a helper or contacting the host.
with patch.object(device, 'console_slot', return_value=None), patch.object(device, 'send') as send, \
        patch.object(sys, 'stderr', io.StringIO()) as error:
    try:
        device.main(['browser', 'example.org'])
    except SystemExit as result:
        assert result.code == 2 and 'console terminal' in error.getvalue()
    else:
        raise AssertionError('preview accepted without a console')
    send.assert_not_called()

with patch.object(device, 'console_slot', return_value=3), patch.object(device, 'send') as send:
    device.main(['browser'])
    send.assert_called_with(dict(op='browser', slot=3))
    for value in ('jole.fi', 'www.example.org:8443/demo?q=hello#part', 'example.org?x=1'):
        device.main(['browser', value])
        send.assert_called_with(dict(op='browser', slot=3, url='https://' + value))
    for value in ['5173/app?x=y#z', 'localhost:5173/app?x=y#z', 'http://localhost:5173/app?x=y#z']:
        device.main(['browser', value])
        send.assert_called_with(dict(op='browser', slot=3, url='http://localhost:5173/app?x=y#z'))
    with TemporaryDirectory(prefix='test site ') as directory:
        page = Path(directory) / 'index.html'
        page.write_text('test')
        for value in [directory, str(page), page.as_uri()]:
            device.main(['browser', value])
            send.assert_called_with(dict(op='browser', slot=3, path=str(page.resolve())))
        with chdir(directory):
            Path('jole.fi').write_text('local')
            for value in ('jole.fi', './jole.fi', 'index.html'):
                device.main(['browser', value])
                send.assert_called_with(dict(op='browser', slot=3, path=str(Path(value).resolve())))
            for value in ('./missing.org', 'file:///missing.org'):
                send.reset_mock()
                try:
                    device.main(['browser', value])
                except FileNotFoundError:
                    pass
                else:
                    raise AssertionError('missing explicit file treated as a website')
                send.assert_not_called()

print('PASS device command arguments, stdin, binary output and console routing for browser, suspend and halt')
