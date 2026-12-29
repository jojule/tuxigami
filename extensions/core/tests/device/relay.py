"""Run the Linux preview relay with its production argv and an actual pseudo-terminal."""
import os
from pathlib import Path
import pty
import select
import socket
import struct
import subprocess
import sys
import tempfile

script = Path(__file__).resolve().parents[2]/'device/relay.py'
header = struct.Struct('!IH')


def exercise(port, directory=None, listener=None):
    master, slave = pty.openpty()
    cmd = [sys.executable, '-IBu', script, str(port)]
    if directory:
        cmd.append(directory)
    process = subprocess.Popen(cmd, stdin=slave, stdout=slave)
    os.close(slave)

    def read(size):
        buf = b''
        while len(buf) < size:
            assert select.select([master], [], [], 5)[0], 'relay timed out'
            chunk = os.read(master, size - len(buf))
            assert chunk
            buf += chunk
        return buf

    try:
        assert read(6) == b'READY\n'
        os.write(master, header.pack(1, 65535))
        assert read(6) == header.pack(1, 65535)
        data = b'GET / HTTP/1.0\r\nHost: localhost\r\n\r\n'
        os.write(master, header.pack(1, len(data)) + data)
        if listener:
            with listener.accept()[0] as conn:
                conn.settimeout(4)
                assert conn.recv(len(data), socket.MSG_WAITALL) == data
                conn.sendall(b'local port')
        out = b''
        while True:
            stream, n = header.unpack(read(6))
            assert stream == 1
            if n == 0:
                break
            out += read(n)
        assert out == b'local port' if listener else out.endswith(b'page preview'), out
    finally:
        os.close(master)
        process.terminate()
        process.wait(timeout=5)


with tempfile.TemporaryDirectory(prefix='test site ') as folder:
    directory = Path(folder).resolve()
    (directory/'index.html').write_text('page preview')
    exercise(65535, directory)
with socket.socket() as server:
    server.bind(('127.0.0.1', 0))
    server.listen()
    server.settimeout(4)
    exercise(server.getsockname()[1], listener=server)
print('PASS isolated file and loopback preview over a terminal channel')
