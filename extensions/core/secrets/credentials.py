"""Tuxigami Keyring. Never persist a secret, signature or pending operation."""
import argparse
import base64
import hashlib
import json
import os
from pathlib import Path
import resource
import select
import socket
import struct
import subprocess
import sys
import threading

BASE = Path('/usr/lib/tuxigami/keyring')
SOCKET = '/run/tuxigami/ssh-agent.sock'
LIMIT = 16384
ALG = b'ecdsa-sha2-nistp256'
RSA = b'ssh-rsa'
RSA_FLAGS = {2: 'rsa-sha2-256', 4: 'rsa-sha2-512'}


def request(op, **fields):
    if subprocess.run([BASE/'query'], check=False).returncode:
        raise PermissionError('Keyring unavailable')
    payload = json.dumps(dict(op=op, **fields), separators=(',', ':')).encode()
    if not 0 < len(payload) <= LIMIT:
        raise ValueError('request size')
    with open('/dev/kotux-services', 'r+b', buffering=0) as bridge:
        wire = struct.pack('<6IQ', 1, 0x4b520001, 32, len(payload), LIMIT, 0, 0) + payload
        if bridge.write(wire) != len(wire) or not select.select([bridge], [], [], 70)[0]:
            raise TimeoutError()
        value = bridge.read(LIMIT)
        if not value:
            raise PermissionError()
        return value


def keys():
    return json.loads(request('list', supportsRSAForSSH=True))


def b64(data):
    return base64.b64encode(data).decode('ascii')


def number(n):
    return struct.pack('>I', n)


def blob(b):
    return number(len(b)) + b


def algorithm(k):
    return RSA if k.get('sshAlgorithm') == 'ssh-rsa' else ALG


def public(k):
    point = base64.b64decode(k['point'], validate=True)
    if algorithm(k) == RSA:
        if k['purpose'] != 'SSH' or k.get('certificate') or len(point) != 256 or point[0] < 128:
            raise ValueError('Invalid RSA authentication key')
        return blob(RSA) + blob(b'\x01\x00\x01') + blob(b'\0' + point)
    return blob(ALG) + blob(b'nistp256') + blob(point)


def fields(data, count):
    result = []
    for _ in range(count):
        if len(data) < 4:
            raise ValueError()
        n = int.from_bytes(data[:4], 'big')
        if n > len(data) - 4:
            raise ValueError()
        result.append(data[4:4+n])
        data = data[4+n:]
    return (*result, data)


class Agent:
    def __init__(self):
        self.bind = None
        self.rejected = False

    def answer(self, packet):
        if self.rejected:
            return b'\x05'
        if packet == b'\x0b':
            identities = []
            for k in keys():
                if k['purpose'] in ('SSH', 'Git signing'):
                    if k.get('certificate'):
                        identities.append(blob(base64.b64decode(k['certificate'])) + blob(k['name'].encode()))
                    identities.append(blob(public(k)) + blob(k['name'].encode()))
            return b'\x0c' + number(len(identities)) + b''.join(identities)
        if packet[0] == 27:
            name, data = fields(packet[1:], 1)
            if name != b'session-bind@openssh.com':
                return b'\x1c'
            if self.bind is not None:
                self.rejected = True
                return b'\x05'
            host, session, proof, forward = fields(data, 3)
            if forward != b'\x00':
                self.rejected = True
                return b'\x05'
            self.bind = host, session, proof
            return b'\x06'
        if packet[0] == 13:
            key, message, flags = fields(packet[1:], 2)
            if len(flags) != 4:
                return b'\x05'
            for k in keys():
                cert = k.get('certificate')
                using_cert = cert and base64.b64decode(cert) == key
                if k['purpose'] not in ('SSH', 'Git signing') or (public(k) != key and not using_cert):
                    continue
                options = {}
                if algorithm(k) == RSA:
                    # The flag must match the signed userauth algorithm.
                    # Never fall back to the SHA-1 signature scheme.
                    signature = RSA_FLAGS.get(int.from_bytes(flags, 'big'))
                    if not signature or not self.bind:
                        return b'\x05'
                    _, auth = fields(message, 1)
                    _, _, _, signed = fields(auth[1:], 3)
                    if not signed.startswith(b'\x01' + blob(signature.encode())):
                        return b'\x05'
                    options['rsaSignature'] = signature
                elif flags != number(0):
                    return b'\x05'
                if k['purpose'] == 'Git signing' and self.bind is None and message.startswith(b'SSHSIG'):
                    result = request('git', id=k['id'], message=b64(message))
                elif k['purpose'] == 'SSH' and self.bind and message.startswith(blob(self.bind[1])):
                    host, _, proof = self.bind
                    result = request('ssh', id=k['id'], message=b64(message), host=b64(host), proof=b64(proof),
                                     certificate=cert if using_cert else None, **options)
                else:
                    return b'\x05'
                return b'\x0e' + blob(result)
        return b'\x05'


def serve():
    import fcntl
    os.umask(0o077)
    lock = open(SOCKET + '.lock', 'a')
    fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
    Path(SOCKET).unlink(missing_ok=True)
    slots = threading.BoundedSemaphore(8)

    def connection(client):
        try:
            with client, client.makefile('rb') as src:
                client.settimeout(75)
                if struct.unpack('3i', client.getsockopt(socket.SOL_SOCKET, socket.SO_PEERCRED, 12))[1] != os.getuid():
                    return
                agent = Agent()
                while header := src.read(4):
                    length, = struct.unpack('>I', header)
                    if not 0 < length <= LIMIT:
                        return
                    data = src.read(length)
                    if len(data) != length:
                        return
                    try:
                        response = agent.answer(data)
                    except (OSError, ValueError, KeyError):
                        response = b'\x05'
                    client.sendall(blob(response))
        except (OSError, struct.error):
            pass
        finally:
            slots.release()

    with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as server:
        server.bind(SOCKET)
        server.listen(8)
        while True:
            client, _ = server.accept()
            if slots.acquire(False):
                threading.Thread(target=connection, args=(client,), daemon=True).start()
            else:
                client.close()


def main():
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    exe = Path(sys.argv[0]).name
    args = sys.argv[1:]
    if exe == 'tuxigami-askpass':
        return emit(request('password', label='SSH'))
    if exe == 'git-credential-tuxigami':
        if args != ['get']:
            return
        fields_in = dict(line.rstrip('\n').split('=', 1) for line in sys.stdin if '=' in line)
        if fields_in.get('protocol') != 'https' or not fields_in.get('host'):
            raise PermissionError()
        value = request('password', label=fields_in['host'])
        if b'\n' in value or b'\r' in value:
            raise ValueError()
        return emit(b'password=' + value)
    if exe == 'tuxigami-card' or args[:1] == ['gpg']:
        sys.path.insert(0, str(BASE))
        import openpgp
        home = Path.home()/'.gnupg-tuxigami'
        if exe == 'tuxigami-card':
            return openpgp.card(home, request)
        if args[1:3] == ['link', '--from-settings'] and len(args) == 5:
            # Normal Keyring RPC stays closed while Settings covers the
            # terminal. These public rows describe the approved slots.
            # Each private operation still requires a live disk grant.
            try:
                if home.is_symlink() or (home.exists() and (not home.is_dir() or any(home.iterdir()))):
                    raise SystemExit(10)
                with open(args[4], 'rb') as source:
                    data = source.read(LIMIT + 1)
                if len(data) > LIMIT:
                    raise ValueError()
                available = json.loads(data)
                if not isinstance(available, list) or not 1 <= len(available) <= 2:
                    raise ValueError()
                for row in available:
                    if (not isinstance(row, dict) or row.get('purpose') not in ('OpenPGP', 'OpenPGP decryption')
                            or not isinstance(row.get('id'), str) or not row['id'] or not row.get('cardAlgorithm')):
                        raise ValueError()
                return openpgp.link(home, Path(args[3]), available, BASE/'tuxigami-card')
            except (ValueError, KeyError, TypeError):
                raise SystemExit(11) from None
            except (OSError, subprocess.CalledProcessError):
                raise SystemExit(12) from None
        if args[1:2] == ['link'] and len(args) == 3:
            try:
                return openpgp.link(home, Path(args[2]), keys(), BASE/'tuxigami-card')
            except (ValueError, OSError, subprocess.CalledProcessError) as exc:
                raise SystemExit(f'Cannot link OpenPGP certificate. {exc}') from None
        if args[1:2] == ['join'] and len(args) == 3:
            signing, = [k for k in keys() if k['purpose'] == 'OpenPGP' and k['name'] == args[2]]
            card = json.loads(request('pgpCard', id=signing['id']))
            if card['signing']['id'] != signing['id']:
                raise ValueError()
            cert = base64.b64decode(card['certificate'], validate=True)
            return openpgp.setup(home, None, signing, card.get('encryption'), request, BASE/'tuxigami-card', cert)
        if args[1:2] == ['setup'] and len(args) in (4, 5):
            available = keys()
            signing, = [k for k in available if k['purpose'] == 'OpenPGP' and k['name'] == args[3]]
            encryption = None
            if len(args) == 5:
                encryption, = [k for k in available if k['purpose'] == 'OpenPGP decryption' and k['name'] == args[4]]
            try:
                return openpgp.setup(home, args[2], signing, encryption, request, BASE/'tuxigami-card')
            except ValueError as exc:
                if str(exc):
                    raise SystemExit(str(exc)) from None
                raise
        if args[1:] == ['status']:
            if not (home/'tuxigami-card.json').is_file():
                raise SystemExit("GnuPG is not configured on this disk. For an existing YubiKey, use Set up GPG in "
                                 "Settings → Secrets or run tuxigami gpg link PUBLIC_CERTIFICATE. "
                                 "For a new identity use tuxigami gpg setup 'Name <me@example.org>' SIGN_NAME [DECRYPT_NAME]")
            os.execv('/usr/bin/gpg', ['gpg', '--homedir', str(home), '--card-status'])
        raise ValueError()
    if args == ['su']:
        os.execv('/usr/bin/sudo', ['sudo', '-i'])
    if args == ['auth', 'test']:
        nonce = os.urandom(24)
        if request('pam', label='test', nonce=b64(nonce)) != nonce:
            raise PermissionError()
        print('Device authentication succeeded')
        return
    if args == ['keyring', 'lock']:
        request('lock')
        return
    if args == ['keyring', 'identities', '--json']:
        print(json.dumps(keys()))
        return
    if args == ['agent']:
        return serve()
    if args in (['keyring', 'status'], ['keyring', 'identities'], ['ssh', 'list']):
        visible = keys()
        if args == ['keyring', 'status']:
            print('Connected to Tuxigami Keyring.')
            if not Path(SOCKET).is_socket():
                print('SSH agent socket missing. Halt and restart Linux with Keyring enabled.')
            elif os.environ.get('SSH_AUTH_SOCK') != SOCKET:
                print('To use the Tuxigami agent in this shell, run: export SSH_AUTH_SOCK=' + SOCKET)
            else:
                print('SSH agent socket:', SOCKET)
            if not any(k['purpose'] in ('SSH', 'Git signing') for k in visible):
                print('No SSH or Git keys shared. In Settings → Secrets, allow this disk to use a key.')
            if any(k['purpose'] in ('OpenPGP', 'OpenPGP decryption') for k in visible):
                print('Check OpenPGP setup with: tuxigami gpg status')
        for k in visible:
            if k['purpose'] in ('SSH', 'Git signing'):
                print(algorithm(k).decode(), b64(public(k)), k['name'], k['purpose'])
            elif args[0] != 'ssh':
                print(k['purpose'], k['name'])
        return
    if len(args) == 3 and args[:2] == ['ssh', 'public']:
        matches = [k for k in keys() if k['name'] == args[2] and k['purpose'] in ('SSH', 'Git signing')]
        if not matches:
            raise SystemExit('No shared SSH or Git key with that name. Check Settings → Secrets and tuxigami ssh list.')
        if len(matches) > 1:
            raise SystemExit('Multiple keys have that name. Allow just one of them for this disk in Settings → Secrets.')
        k = matches[0]
        print(algorithm(k).decode(), b64(public(k)), k['name'])
        return
    if len(args) == 3 and args[:2] == ['password', 'request']:
        if sys.stdout.isatty():
            raise SystemExit("tuxigami: Won't print a password to the terminal. "
                             "Pipe the output to a program that reads passwords from stdin.")
        return emit(request('password', label=args[2]))
    if args and args[0] == 'run':
        parser = argparse.ArgumentParser()
        parser.add_argument('--secret', required=True, metavar='NAME=TOKEN')
        parser.add_argument('--stdin', action='store_true')
        parser.add_argument('command', nargs=argparse.REMAINDER)
        opts = parser.parse_args(args[1:])
        name, token = opts.secret.split('=', 1)
        if not name.isidentifier() or len(opts.command) < 2 or opts.command[0] != '--':
            parser.error('Use --secret NAME=TOKEN -- command')
        secret = request('token', label=token)
        if opts.stdin:
            # No shell or temporary file. Keep the value out of argv.
            raise SystemExit(subprocess.run(opts.command[1:], input=secret).returncode)
        env = os.environ.copy()
        env[name] = secret.decode()
        os.execvpe(opts.command[1], opts.command[1:], env)
    raise SystemExit('Invalid arguments. Run tuxigami --help.')


def emit(value):
    sys.stdout.buffer.write(value + b'\n')
