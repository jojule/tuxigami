"""One unprivileged command, one immutable Linux destination, no DNS."""
from pathlib import Path
import os
import select
import socket
import struct
import sys
import tty
import time

if len(sys.argv) not in (2, 3):
    sys.exit(1)
port = int(sys.argv[1])
if os.getuid() == 0 or not 1024 <= port <= 65535 or port in (2222, 2223):
    sys.exit(1)
files = len(sys.argv) == 3
if files:
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from web_files import file_peer

tty.setraw(0)
header = struct.Struct("!IH")
OPEN = 65535
LIMIT = 8192
peers = {}
pending = bytearray()


def send(channel, data=b"", opening=False):
    block = memoryview(header.pack(channel, OPEN if opening else len(data)) + data)
    while block:
        block = block[os.write(1, block):]


def close(channel):
    if channel in peers:
        peers.pop(channel).close()
    send(channel)


def process(channel, length, data):
    if length == OPEN:
        if channel in peers or len(peers) >= 16:
            close(channel)
            return
        peer = file_peer() if files else socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        peers[channel] = peer
        peer.settimeout(2)
        try:
            if not files:
                peer.connect(("127.0.0.1", port))
            send(channel, opening=True)
        except OSError:
            close(channel)
    elif not length:
        if channel in peers:
            peers.pop(channel).close()
    elif channel in peers:
        try:
            peers[channel].sendall(data)
        except OSError:
            close(channel)


os.write(1, b"READY\n")
# On cold restore the old WebKit process has gone away. Release its PTY.
expires = time.monotonic() + 30
while time.monotonic() < expires:
    ready = select.select([0, *peers.values()], [], [], 5)[0]
    if 0 in ready:
        chunk = os.read(0, LIMIT)
        if not chunk:
            break
        expires = time.monotonic() + 30
        pending.extend(chunk)
        while len(pending) >= header.size:
            channel, length = header.unpack_from(pending)
            if length != OPEN and length > LIMIT:
                sys.exit(1)
            size = header.size + (0 if length == OPEN else length)
            if len(pending) < size:
                break
            process(channel, length, pending[header.size:size])
            del pending[:size]
    for channel, peer in list(peers.items()):
        if peer in ready:
            try:
                chunk = peer.recv(LIMIT)
            except OSError:
                chunk = None
            if chunk:
                send(channel, chunk)
            else:
                close(channel)
