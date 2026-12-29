"""Read-only static site for one preview. No listening socket, listings or CGI."""
import os
import socket
import stat
import sys
import threading
from http.server import BaseHTTPRequestHandler
from urllib.parse import unquote

if os.getuid() == 0 or len(sys.argv) != 3 or not sys.argv[2].startswith('/'):
    sys.exit(1)

def child(parent, name, directory):
    if not name or name.startswith('.') or '/' in name or '\\' in name or '\0' in name:
        raise ValueError()
    flags = os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK
    return os.open(name, flags | (os.O_DIRECTORY if directory else 0), dir_fd=parent)

# Pin the approved Linux directory. Walk every component relative to an
# already opened parent, including when the user edits the site during reload.
root = os.open('/', os.O_RDONLY | os.O_DIRECTORY)
for component in sys.argv[2].split('/')[1:]:
    next_dir = child(root, component, True)
    os.close(root)
    root = next_dir

class Page(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass  # stdout and stderr share the binary relay

    def do_GET(self):
        fd = os.dup(root)
        try:
            path = unquote(self.path.partition('?')[0], errors='strict')
            if not path.startswith('/'):
                raise ValueError()
            if path.endswith('/'):
                path += 'index.html'
            parts = path[1:].split('/')
            for i, part in enumerate(parts):
                entry = child(fd, part, i < len(parts)-1)
                os.close(fd)
                fd = entry
            info = os.fstat(fd)
            if not stat.S_ISREG(info.st_mode) or info.st_size > 16777216:
                raise ValueError()
            import mimetypes
            mime = mimetypes.guess_type(path)[0] or 'text/plain'
            self.send_response(200)
            self.send_header('Content-Type', mime)
            self.send_header('Content-Length', str(info.st_size))
            self.send_header('Cache-Control', 'no-store')
            self.send_header('X-Content-Type-Options', 'nosniff')
            self.send_header('Content-Security-Policy', "default-src 'self' data: blob: 'unsafe-inline'; base-uri 'none'; form-action 'none'; frame-ancestors 'none'")
            self.end_headers()
            if self.command == 'GET':
                remaining = info.st_size
                while remaining:
                    chunk = os.read(fd, min(remaining, 16384))
                    if not chunk:
                        break
                    self.wfile.write(chunk)
                    remaining -= len(chunk)
        except (OSError, ValueError):
            self.send_error(404, 'File unavailable')
        finally:
            os.close(fd)

    do_HEAD = do_GET

def file_peer():
    client, server = socket.socketpair()
    def serve():
        with server:
            server.settimeout(10)
            try:
                Page(server, ('127.0.0.1', 0), None)
            except OSError:
                pass
    threading.Thread(target=serve, daemon=True).start()
    return client
