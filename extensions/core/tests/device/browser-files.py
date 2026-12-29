"""Exercise the Linux file reader over private socket pairs."""
import http.client
import os
from pathlib import Path
import runpy
import sys
import tempfile

with tempfile.TemporaryDirectory() as temp:
    base = Path(temp).resolve()
    folder = base / "demo site"
    folder.mkdir()
    (folder / 'index.html').write_text('demo')
    (folder / '.secret').write_text('hidden')
    (base / 'outside').write_text('private')
    (folder / 'link').symlink_to(base / 'outside')
    (folder / 'parent').symlink_to(base)
    (folder / 'assets').mkdir()
    asset = folder / 'assets' / 'hello world.js'
    asset.write_text('initial')
    os.mkfifo(folder / 'pipe')
    sys.argv[1:] = ['65535', str(folder)]
    server = runpy.run_path(str(Path(__file__).resolve().parents[2]/'device/web_files.py'))

    def get(url, status=200, method='GET'):
        with server['file_peer']() as client:
            client.settimeout(4)
            client.sendall(f'{method} {url} HTTP/1.1\r\nHost: linux.localhost:65535\r\n\r\n'.encode())
            response = http.client.HTTPResponse(client, method=method)
            response.begin()
            assert response.status == status, (url, response.status)
            if status == 200:
                assert response.headers['Cache-Control'] == 'no-store'
                assert 'Content-Security-Policy' in response.headers
            return response.read()

    assert get('/') == b'demo'
    assert get('/assets/hello%20world.js?version=1') == b'initial'
    asset.write_text('new')
    assert get('/assets/hello%20world.js') == b'new'
    for bad in ['/.secret', '/%2esecret', '/../outside', '/%2e%2e/outside', '/link',
                '/parent/outside', '/pipe', '/%00', '/assets/', '/assets/%2e%2e/index.html']:
        get(bad, 404)
    get('/index.html', 501, method='POST')
    folder.rename(base / 'original')
    folder.symlink_to(base)
    assert get('/') == b'demo'
    get('/outside', 404)
    os.close(server['root'])
print('PASS read-only file preview, reload, pinned directory, hidden files, symlinks and traversal')
