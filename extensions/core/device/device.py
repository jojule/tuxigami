"""Device commands for tuxigami. The host independently validates every request."""
import argparse
import json
import os
from pathlib import Path
import re
import select
import struct
import sys
import tempfile
from urllib.parse import unquote, urlsplit

OP = 0x54580001
PACKET = 16384
LIMIT = 16 * 1024 * 1024
HEADER = 37  # Direction and host-generated UUID.
VERSION = Path(__file__).with_name('version').read_text().strip()

HELP = """Files and sharing
  open FILE|URL        Open a document or an external link
  preview FILE         Preview with Quick Look
  share ITEM...        Share files, a web link or piped text
  save FILE            Export a copy to Files
  print FILE           Show print options
  pick                 Pick a file and print its Linux path
  folders              List connected folders
  connect              Open Connect Folder in Settings

Clipboard and apps
  copy                 Copy text from stdin
  paste [--image]      Write clipboard text or PNG to stdout
  safari URL           Open externally via the system browser
  browser [URL|FILE]   Preview a website, Linux port or file in this terminal
  mail TO...           Draft a message with the body from stdin
  qr [TEXT]            Show a QR code for text or stdin
  photo                Save a new JPEG here or pipe the image to stdout
  pick --photo         Choose a photo and write JPEG to stdout
  scan                 Scan documents and write PDF to stdout

System
  suspend              Save and pause this Linux session
  halt                 Sync the disk and shut down Linux
  status [--json]      Show version and host features
  ports                List Linux listeners and forwarding
  port open PORT[/PATH]  Request a local preview in the host browser
  doctor               Check the guest installation and connection

Examples
  git diff | tuxigami share --name changes.patch -
  tuxigami photo > image.jpg
  git log -5 --oneline | tuxigami mail dev@example.org -s Changes"""


def exchange(data):
    if not 0 < len(data) <= PACKET:
        raise SystemExit('tuxigami: request too large (16 KiB including metadata)')
    packet = struct.pack('<6IQ', 1, OP, 32, len(data), PACKET, 0, 0) + data
    try:
        with open('/dev/kotux-services', 'r+b', buffering=0) as service:
            if service.write(packet) == len(packet) and select.select([service], [], [], 130)[0]:
                result = service.read(PACKET)
                if result:
                    return result
    except PermissionError:
        raise SystemExit('tuxigami: cannot access /dev/kotux-services. Enable Core in Machine → Extensions, '
                         'then choose Machine → Halt and start Linux again.')
    except FileNotFoundError:
        raise SystemExit('tuxigami: /dev/kotux-services is missing. Start Linux with device services enabled.')
    except OSError as error:
        raise SystemExit(f'tuxigami: /dev/kotux-services: {error.strerror}. Return to the terminal and try again.')
    raise SystemExit('tuxigami: device request timed out or was interrupted. Return to the terminal and try again.')


def send(request, content=b''):
    reply = exchange(json.dumps(request, ensure_ascii=False, separators=(',', ':')).encode())
    position = 0
    while reply[:1] == b'>' and len(reply) == HEADER and position < len(content):
        chunk = content[position:position + PACKET - HEADER]
        position += len(chunk)
        reply = exchange(reply + chunk)
    result = bytearray()
    while reply[:1] == b'<' and len(reply) > HEADER and len(result) < LIMIT:
        result.extend(reply[HEADER:])
        reply = exchange(reply[:HEADER])
    if reply[:1] == b'-':
        raise SystemExit('tuxigami: ' + reply[1:].decode('utf-8', 'replace'))
    if reply == b'!':
        raise SystemExit(130)
    if reply[:1] != b'+' or position != len(content) or len(result) + len(reply) - 1 > LIMIT:
        raise SystemExit('tuxigami: invalid host response')
    result.extend(reply[1:])
    return bytes(result)


def stdin_text(optional=False):
    if sys.stdin.isatty() and optional:
        return ''
    data = sys.stdin.buffer.read(PACKET + 1)
    if len(data) > PACKET:
        raise SystemExit('tuxigami: text too long. Share a named file instead.')
    return data.decode('utf-8')


def files(request, paths, name=None):
    if len(paths) > 16:
        raise SystemExit('tuxigami: select at most 16 files')
    data = bytearray()
    request['files'] = []
    for path in paths:
        if path == '-':
            part = sys.stdin.buffer.read(LIMIT + 1 - len(data))
        else:
            with open(path, 'rb') as stream:
                part = stream.read(LIMIT + 1 - len(data))
        if len(part) + len(data) > LIMIT:
            raise SystemExit('tuxigami: files exceed 16 MiB in total')
        request['files'].append(dict(name=name or ('stdin.txt' if path == '-' else Path(path).name), size=len(part)))
        data.extend(part)
    return data


def console_slot():
    # A command substitution may redirect all three standard descriptors.
    # tty_nr still names the controlling terminal. It's a routing hint only.
    tty = int(Path('/proc/self/stat').read_bytes().rsplit(b') ', 1)[1].split()[4])
    for slot in range(9):
        try:
            if tty and os.stat(f'/dev/ttyP{slot}').st_rdev == tty:
                return slot
        except FileNotFoundError:
            pass
    return None


def browser(args):
    parser = argparse.ArgumentParser(prog='tuxigami browser', allow_abbrev=False,
        description='Open a private preview in this console.')
    parser.add_argument('target', nargs='?', metavar='URL|PORT|FILE',
                        help='Domain, HTTPS URL, localhost:PORT/path, PORT, Linux file or folder with index.html')
    target = parser.parse_args(args).target
    slot = console_slot()
    if target:
        first, separator, suffix = target.partition('/')
        if first.isascii() and first.isdecimal() and not Path(target).exists():
            target = 'localhost:' + first + separator + suffix
        if target.lower().startswith(('localhost:', '127.0.0.1:', '[::1]:')):
            scheme = 'https' if target.partition('/')[0].endswith(':8443') else 'http'
            target = scheme + '://' + target
        elif re.match(r'(?ai)^(?:[a-z0-9][a-z0-9-]*\.)+[a-z][a-z0-9-]*(?::[0-9]+)?(?:[/?#]|$)', target):
            # An existing dotted file, directory or symlink takes precedence.
            # Explicit ./ paths and file: URLs never reach this branch.
            if not os.path.lexists(first):
                target = 'https://' + target
    if slot is None:
        parser.error('open a preview from a Tuxigami console terminal')
    request = dict(op='browser', slot=slot)
    if target is not None:
        if target.lower().startswith(('https://', 'http://')):
            request['url'] = target
        else:
            if target.lower().startswith('file:'):
                parts = urlsplit(target)
                if parts.netloc not in ('', 'localhost') or parts.query or parts.fragment:
                    parser.error('expected a local file URL')
                target = unquote(parts.path, errors='strict')
            elif '://' in target:
                parser.error('use an HTTP(S) URL or a Linux file')
            if not target:
                parser.error('expected a URL or file')
            path = Path(target).resolve(strict=True)
            if path.is_dir():
                path = path / 'index.html'
            if path.is_symlink() or not path.is_file() or not os.access(path, os.R_OK):
                parser.error('expected a readable file or a folder with index.html')
            request['path'] = str(path)
    send(request)


def main(args):
    cmd, rest = args[0], args[1:]
    if cmd == 'browser':
        return browser(rest)
    parser = argparse.ArgumentParser(prog='tuxigami ' + cmd, allow_abbrev=False)
    request = dict(op=cmd)
    body = b''
    binary = cmd in ('photo', 'scan')
    if cmd in ('open', 'preview', 'share', 'print', 'save'):
        parser.add_argument('--name', help='Filename for a single item, including piped input')
        parser.add_argument('items', nargs='*' if cmd == 'share' else 1, metavar='ITEM')
        opts = parser.parse_args(rest)
        items = opts.items
        if not items and sys.stdin.isatty():
            parser.error('provide a file, URL or piped text')
        if opts.name and len(items) > 1:
            parser.error('--name requires one item')
        if not opts.name and cmd == 'share' and (not items or items == ['-']):
            request['text'] = stdin_text()
        elif not opts.name and cmd in ('open', 'share') and len(items) == 1 and items[0].lower().startswith(('http://', 'https://')):
            request['url'] = items[0]
        else:
            body = files(request, items or ['-'], opts.name)
    elif cmd == 'mail':
        parser.add_argument('to', nargs='+', metavar='TO')
        parser.add_argument('-s', '--subject', default='')
        parser.add_argument('-cc', '--cc', action='append', default=[])
        parser.add_argument('--bcc', action='append', default=[])
        parser.add_argument('--attach', action='append', default=[], metavar='FILE')
        opts = parser.parse_args(rest)
        request.update(to=opts.to, cc=opts.cc, bcc=opts.bcc, subject=opts.subject, text=stdin_text(optional=True))
        if opts.attach:
            if '-' in opts.attach:
                parser.error('stdin supplies the body. Attach a named file.')
            body = files(request, opts.attach)
    elif cmd in ('qr', 'copy'):
        parser.add_argument('text', nargs='?', help='Defaults to stdin')
        value = parser.parse_args(rest).text
        request['text'] = value if value is not None else stdin_text()
    elif cmd == 'safari':
        parser.add_argument('url', metavar='HTTP(S)-URL')
        request['url'] = parser.parse_args(rest).url
    elif cmd == 'paste':
        parser.add_argument('--image', action='store_true')
        binary = parser.parse_args(rest).image
        if binary:
            request['op'] = 'pasteImage'
    elif cmd == 'pick':
        parser.add_argument('--photo', action='store_true', help='Write a JPEG to stdout instead of a path')
        binary = parser.parse_args(rest).photo
        if not binary:
            slot = console_slot()
            if slot is None:
                parser.error('select a file from a Tuxigami console terminal')
            request.update(op='pickFile', slot=slot)
    elif cmd == 'port':
        parser.add_argument('action', choices=['open'])
        parser.add_argument('target', metavar='PORT[/PATH]')
        port, _, path = parser.parse_args(rest).target.partition('/')
        if not port.isascii() or not port.isdecimal() or not 1024 <= int(port) <= 65535 or int(port) in (2222, 2223):
            parser.error('expected a Linux service port from 1024 to 65535, excluding 2222 and 2223')
        scheme = 'https' if int(port) == 8443 else 'http'
        request.update(url=f'{scheme}://localhost:{int(port)}/{path}')
    elif cmd in ('suspend', 'halt'):
        parser.description = ('Save this Linux session and pause all programs immediately.' if cmd == 'suspend' else
                              'Sync the disk and stop all Linux processes. Confirm in Tuxigami.')
        parser.parse_args(rest)
        slot = console_slot()
        if slot is None:
            parser.error(f'run {cmd} from a Tuxigami console terminal')
        request['slot'] = slot
    elif cmd in ('status', 'doctor'):
        parser.add_argument('--json', action='store_true')
        opts = parser.parse_args(rest)
        if cmd == 'doctor':
            for path in ('/dev/kotux-services', '/run/tuxigami/ssh-agent.sock'):
                print(path, 'present' if Path(path).exists() else 'absent', file=sys.stderr)
        info = json.loads(send({'op': 'status'}))
        info['cli'] = VERSION
        print(json.dumps(info) if opts.json else '\n'.join(f'{k}: {v}' for k, v in sorted(info.items())))
        return
    elif cmd in ('ports', 'folders', 'scan', 'photo', 'connect'):
        parser.parse_args(rest)
    else:
        raise SystemExit('Unknown command. Run tuxigami --help.')
    if binary and sys.stdout.isatty():
        if cmd != 'photo':
            parser.error('redirect binary output to a file or pipe')
        jpeg = send(request)
        with tempfile.NamedTemporaryFile(dir='.', prefix='photo-', suffix='.jpg', delete=False) as photo:
            try:
                photo.write(jpeg)
                photo.flush()
            except OSError:
                os.unlink(photo.name)
                raise
        print(Path(photo.name).name)
        return
    sys.stdout.buffer.write(send(request, body))
