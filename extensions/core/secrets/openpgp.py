"""OpenPGP v4 public certificates and GnuPG Assuan card adapter.

Public card metadata lives in a dedicated GNUPGHOME. The only private
operations are explicit calls to the attached device. No PIN emulation.
"""
import base64
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile

OID = bytes.fromhex('082A8648CE3D030107')


def u(n, size=4):
    return n.to_bytes(size, 'big')


def mpi(data):
    n = int.from_bytes(data, 'big')
    return u(n.bit_length(), 2) + u(n, (n.bit_length()+7)//8)


def length(n):
    if n < 192:
        return bytes([n])
    if n <= 8383:
        return u(n - 192 + 0xc000, 2)
    return b'\xff' + u(n)


def packet(tag, data):
    return bytes([192 | tag]) + length(len(data)) + data


def frame(data):
    return b'\x99' + u(len(data), 2) + data


def sub(tag, data):
    return length(1 + len(data)) + bytes([tag]) + data


def key(entry, encryption):
    q = base64.b64decode(entry['point'], validate=True)
    if len(q) != 65 or q[0] != 4:
        raise ValueError()
    body = b'\x04' + u(entry['created']) + bytes([18 if encryption else 19]) + OID + mpi(q)
    if encryption:
        body += bytes([3, 1, 8, 7])  # RFC 6637 SHA-256 + AES-128
    entry['fpr'] = hashlib.sha1(frame(body)).hexdigest().upper()
    return body


def certificate(user, signing, encryption, request):
    uid = user.encode()
    if not 1 <= len(uid) <= 180 or not user.isprintable():
        raise ValueError()
    primary = key(signing, False)
    fingerprint = bytes.fromhex(signing['fpr'])

    def signature(kind, date, flags, payload):
        hashed = sub(33, b'\x04' + fingerprint) + sub(2, u(date)) + sub(27, bytes([flags]))
        if kind == 19:
            hashed += sub(11, bytes([9, 8, 7])) + sub(21, bytes([8, 10, 9])) + sub(30, b'\x01')
        header = bytes([4, kind, 19, 8]) + u(len(hashed), 2) + hashed
        data = frame(primary) + payload + header + b'\x04\xff' + u(len(header))
        digest = hashlib.sha256(data).digest()
        sig = request('pgpSign', id=signing['id'], message=base64.b64encode(digest).decode())
        if len(sig) != 64:
            raise ValueError()
        issuer = sub(16, fingerprint[-8:])
        return packet(2, header + u(len(issuer), 2) + issuer + digest[:2] + mpi(sig[:32]) + mpi(sig[32:]))

    data = packet(6, primary) + packet(13, uid)
    data += signature(19, signing['created'], 3, b'\xb4' + u(len(uid)) + uid)
    if encryption:
        body = key(encryption, True)
        data += packet(14, body) + signature(24, max(signing['created'], encryption['created']), 12, frame(body))
    return data


def setup(home, user, signing, encryption, request, program, public=None):
    if any(k and k.get('cardAlgorithm', 'p256') != 'p256' for k in (signing, encryption)):
        raise ValueError('Use tuxigami gpg link PUBLIC_CERTIFICATE with your existing public certificate')
    home.mkdir(mode=0o700, parents=True, exist_ok=True)
    if any(home.iterdir()):
        raise ValueError('Use a fresh GnuPG home')
    if public is None:
        public = certificate(user, signing, encryption, request)
    else:
        key(signing, False)
        if encryption:
            key(encryption, True)
    gpg = ['gpg', '--no-options', '--homedir', str(home), '--batch']
    info = subprocess.check_output(gpg + ['--no-autostart', '--with-colons', '--with-keygrip', '--show-keys'], input=public)
    grips = {}
    fingerprint = None
    for row in info.decode().splitlines():
        if row.startswith('fpr:'):
            fingerprint = row.split(':')[9]
        if row.startswith('grp:') and fingerprint:
            grips[fingerprint] = row.split(':')[9]
            fingerprint = None
    entries = [signing, encryption] if encryption else [signing]
    for entry in entries:
        grip = grips[entry["fpr"]]
        if not re.fullmatch('[0-9A-F]{40}', grip):
            raise ValueError()
        entry['grip'] = grip
    install(gpg, home, entries, public, program)


def install(gpg, home, entries, public, program):
    (home/'tuxigami-card.json').write_text(json.dumps(entries))
    (home/'gpg-agent.conf').write_text('scdaemon-program ' + str(program) + '\n')
    (home/'public.gpg').write_bytes(public)
    subprocess.run(gpg + ['--import'], input=public, check=True)
    subprocess.run(gpg + ['--card-status'], check=True)


def public_packets(data):
    """Accept one definite-length, public-only certificate before import."""
    start = 0
    primaries = 0
    while start < len(data):
        header = data[start]
        start += 1
        if not header & 128 or start == len(data):
            raise ValueError('Invalid OpenPGP packet')
        if header & 64:
            tag = header & 63
            first = data[start]
            start += 1
            if first < 192:
                size = first
            elif first < 224 and start < len(data):
                size = (first - 192) * 256 + data[start] + 192
                start += 1
            elif first == 255:
                size = int.from_bytes(data[start:start+4], 'big')
                start += 4
            else:
                raise ValueError('Unsupported packet length')
        else:
            tag = (header >> 2) & 15
            n = 1 << (header & 3)
            if n == 8:
                raise ValueError('Unsupported packet length')
            size = int.from_bytes(data[start:start+n], 'big')
            start += n
        primaries += tag == 6
        if tag not in (6, 13, 17, 2, 14) or primaries != 1 or not 0 < size <= len(data) - start:
            raise ValueError('Use gpg --export for a single public certificate')
        if tag in (6, 14) and data[start] != 4:
            raise ValueError('Expected an OpenPGP v4 key')
        start += size
    if primaries != 1:
        raise ValueError('Missing public certificate')


def inspect_certificate(path):
    with path.open('rb') as source:
        public = source.read(4 * 1024 * 1024 + 1)
    if len(public) > 4 * 1024 * 1024:
        raise ValueError('Certificate exceeds 4 MiB')
    # GnuPG validates self-signatures and subkey bindings in isolation. Only
    # its public re-export can reach the dedicated Tuxigami keyring.
    with tempfile.TemporaryDirectory(prefix='tx-gpg-') as temp:
        gpg = ['gpg', '--no-options', '--homedir', temp, '--batch', '--no-autostart']
        if public.startswith(b'-----BEGIN PGP PUBLIC KEY BLOCK-----'):
            public = subprocess.check_output(gpg + ['--dearmor'], input=public)
        public_packets(public)
        subprocess.run(gpg + ['--quiet', '--import'], input=public, check=True)
        info = subprocess.check_output(gpg + ['--with-colons', '--with-keygrip', '--with-key-data', '--list-keys'])
        public = subprocess.check_output(gpg + ['--export'])
    keys = []
    key = None
    for line in info.decode('utf-8', 'replace').splitlines():
        row = line.split(':')
        if row[0] in ('pub', 'sub'):
            usable = row[1] not in ('r', 'e', 'd', 'i') and 'D' not in row[11]
            if row[0] == 'pub' and (keys or not usable):
                raise ValueError('Expected one valid public certificate')
            # Lowercase flags identify this key's capabilities. Uppercase
            # flags on the primary summarize capabilities of all subkeys.
            key = dict(algorithm=row[3], created=int(row[5]), usage=row[11] if usable else '', params={})
            keys.append(key)
        elif key is None:
            continue
        elif row[0] == 'pkd':
            key['params'][row[1]] = bytes.fromhex(row[3])
        elif row[0] in ('grp', 'fpr'):
            key[row[0]] = row[9]
    return public, keys


def matches(key, entry, slot):
    point = base64.b64decode(entry['point'], validate=True)
    fpr = entry.get('cardFingerprint')
    if fpr and fpr != key.get('fpr'):
        return False
    if ('s' if slot == 1 else 'e') not in key['usage']:
        return False
    algo = entry['cardAlgorithm']
    params = key['params']
    if algo == 'rsa':
        return (key['algorithm'] == '1' and len(point) in (256, 384, 512)
                and params.get('0') == point and params.get('1') == b'\x01\x00\x01')
    curves = {('ed25519', 1): ('22', bytes.fromhex('092B06010401DA470F01')),
              ('cv25519', 2): ('18', bytes.fromhex('0A2B060104019755010501')),
              ('p256', 1): ('19', OID), ('p256', 2): ('18', OID)}
    if (algo, slot) not in curves:
        return False
    algorithm, oid = curves[algo, slot]
    q = point if algo == 'p256' else b'\x40' + point
    return key['algorithm'] == algorithm and params.get('0') == oid and params.get('1') == q


def link(home, path, available, program):
    if home.exists() and any(home.iterdir()):
        raise ValueError('Use a fresh GnuPG home')
    public, keys = inspect_certificate(path)
    entries = []
    for slot, purpose in enumerate(('OpenPGP', 'OpenPGP decryption'), 1):
        allowed = [k for k in available if k['purpose'] == purpose and k.get('cardAlgorithm')]
        if not allowed:
            continue
        if len(allowed) != 1:
            raise ValueError(f'Allow only one YubiKey key for {purpose} on this disk')
        entry = allowed[0]
        found = [k for k in keys if matches(k, entry, slot)]
        if len(found) != 1 or not all(re.fullmatch('[0-9A-F]{40}', found[0].get(f, '')) for f in ('fpr', 'grp')):
            raise ValueError(f'No unique usable {purpose} key matches this YubiKey slot')
        key = found[0]
        entries.append(dict(entry, slot=slot, grip=key['grp'], fpr=key['fpr'], created=key['created']))
    if not entries:
        raise ValueError('Allow an OpenPGP YubiKey slot for this disk in Settings → Secrets')
    home.mkdir(mode=0o700, parents=True, exist_ok=True)
    if any(home.iterdir()):
        raise ValueError('Use a fresh GnuPG home')
    gpg = ['gpg', '--no-options', '--homedir', str(home), '--batch']
    install(gpg, home, entries, public, program)


def atom(data):
    return str(len(data)).encode() + b':' + data


def sexp(entry):
    point = base64.b64decode(entry['point'], validate=True)
    algo = entry.get('cardAlgorithm', 'p256')
    if algo == 'rsa':
        return b'(10:public-key(3:rsa(1:n' + atom(b'\x00' + point) + b')(1:e3:\x01\x00\x01)))'
    curves = {'p256': b'(5:curve10:NIST P-256)', 'ed25519': b'(5:curve7:Ed25519)(5:flags5:eddsa)',
              'cv25519': b'(5:curve10:Curve25519)(5:flags9:djb-tweak)'}
    q = point if algo == 'p256' else b'\x40' + point
    return b'(10:public-key(3:ecc' + curves[algo] + b'(1:q' + atom(q) + b')))'


def key_attr(k, slot):
    algo = k.get('cardAlgorithm', 'p256')
    if algo == 'rsa':
        return '1 rsa' + str(len(base64.b64decode(k['point'], validate=True)) * 8)
    return {'p256': ('19' if slot == 1 else '18') + ' nistp256',
            'ed25519': '22 ed25519', 'cv25519': '18 cv25519'}[algo]


def card(home, request, trace=None):
    keys = json.loads((home/'tuxigami-card.json').read_bytes())
    slots = {k.get('slot', i): k for i, k in enumerate(keys, 1)}
    serial = 'D276000124010304FF00' + keys[0]['fpr'][-8:] + '0000'
    buf = b''
    def status(name, value):
        print('S', name, value, flush=True)

    def data(value):
        line = value.replace(b'%', b'%25').replace(b'\r', b'%0D').replace(b'\n', b'%0A')
        sys.stdout.buffer.write(b'D ' + line + b'\n')
        sys.stdout.buffer.flush()

    def attribute(name):
        values = {'SERIALNO': serial, 'APPTYPE': 'OPENPGP', 'DISP-NAME': 'Tuxigami',
                  'DISP-LANG': 'en', 'DISP-SEX': '9', 'PUBKEY-URL': '', 'LOGIN-DATA': '',
                  'CHV-STATUS': '1 32 32 32 3 0 3', 'SIG-COUNTER': '0',
                  'EXTCAP': 'ki=0 aac=0 kdf=0', 'KEY-STATUS': f'1 {int(1 in slots)} 2 {int(2 in slots)} 3 0',
                  'MANUFACTURER': '65280 Tuxigami'}
        if name in values:
            status(name, values[name])
        elif name in ('KEY-FPR', 'KEY-TIME', 'KEY-ATTR'):
            for i, k in slots.items():
                value = {'KEY-FPR': k['fpr'], 'KEY-TIME': str(k['created']),
                         'KEY-ATTR': key_attr(k, i)}[name]
                status(name, str(i) + ' ' + value)
        else:
            raise ValueError()

    print('OK Tuxigami', flush=True)
    for line in sys.stdin.buffer:
        try:
            args = line.strip().decode('ascii').split()
            if not args or args[0].startswith('#'):
                continue
            cmd = args[0]
            if trace:
                trace(cmd if cmd == 'SETDATA' else ' '.join(args))
            if cmd == 'BYE':
                return
            if cmd in ('RESET', 'RESTART'):
                buf = b''
            elif cmd in ('OPTION', 'LOCK', 'UNLOCK'):
                pass
            elif cmd == 'GETINFO':
                if args[1] == 'version':
                    data(b'2.4.7')  # implemented scdaemon protocol compatibility level
                elif args[1] == 'pid':
                    data(str(os.getpid()).encode())
                elif args[1] in ('reader_list', 'app_list'):
                    data(b'openpgp:\n')
                else:
                    raise ValueError()
            elif cmd == 'SERIALNO':
                attribute('SERIALNO')
            elif cmd == 'GETATTR':
                attribute(args[-1])
            elif cmd in ('LEARN', 'KEYINFO'):
                if cmd == 'LEARN':
                    for name in ('SERIALNO', 'APPTYPE', 'DISP-NAME', 'CHV-STATUS', 'KEY-FPR', 'KEY-TIME', 'KEY-ATTR'):
                        attribute(name)
                for i, k in slots.items():
                    usage = 's' if i == 1 else 'e'
                    if cmd == 'LEARN':
                        status('KEYPAIRINFO', f"{k['grip']} OPENPGP.{i} {usage} {k['created']}")
                    elif '--list' in args or k['grip'] in args:
                        status('KEYINFO', f"{k['grip']} T {serial} OPENPGP.{i} - - - - -")
            elif cmd == 'READKEY':
                entry, = [k for i, k in slots.items() if args[-1] in (f'OPENPGP.{i}', k['grip'])]
                data(sexp(entry))
            elif cmd == 'SETDATA':
                buf = (buf if '--append' in args else b'') + bytes.fromhex(args[-1])
                if len(buf) > 1024:
                    raise ValueError()
            elif cmd in ('PKSIGN', 'PKDECRYPT'):
                value, buf = buf, b''
                i = 1 if cmd == 'PKSIGN' else 2
                k = slots[i]
                algo = k.get('cardAlgorithm', 'p256')
                size = len(base64.b64decode(k['point'], validate=True))
                if args[-1] not in (f'OPENPGP.{i}', k['grip']):
                    raise ValueError()
                if i == 1:
                    # Some agents prepend the ASN.1 DigestInfo used by smartcards.
                    prefixes = {'--hash=sha256': ('3031300d060960864801650304020105000420', 32),
                                '--hash=sha384': ('3041300d060960864801650304020205000430', 48),
                                '--hash=sha512': ('3051300d060960864801650304020305000440', 64)}
                    prefix, digest_size = prefixes[args[1]]
                    if len(value) != digest_size:
                        value = value.removeprefix(bytes.fromhex(prefix))
                    if len(value) != digest_size:
                        raise ValueError()
                    result = request('pgpSign', id=k['id'], message=base64.b64encode(value).decode())
                    if len(result) != (size if algo == 'rsa' else 64):
                        raise ValueError()
                    data(result)
                elif algo == 'rsa':
                    # The RSA MPI may have a sign byte or omit leading zeros.
                    if len(value) == size + 1 and value[0] == 0:
                        value = value[1:]
                    if not 0 < len(value) <= size:
                        raise ValueError()
                    result = request('pgpDecrypt', id=k['id'], message=base64.b64encode(value.rjust(size, b'\0')).decode())
                    if len(result) not in (19, 27, 35):
                        raise ValueError()
                    status('PADDING', '0')
                    data(result)
                else:
                    if algo == 'cv25519':
                        # Agents may already have removed the opaque MPI marker.
                        if len(value) == 33 and value[0] == 0x40:
                            value = value[1:]
                        if len(value) != 32:
                            raise ValueError()
                    elif algo != 'p256' or len(value) != 65 or value[0] != 4:
                        raise ValueError()
                    result = request('pgpDecrypt', id=k['id'], message=base64.b64encode(value).decode())
                    if len(result) != 32 or not any(result):
                        raise ValueError()
                    data(bytes([0x40 if algo == 'cv25519' else 0x41]) + result)
            else:
                raise ValueError()
            print('OK', flush=True)
        except (ValueError, OSError, IndexError, KeyError):
            buf = b''
            print('ERR 100663355 Operation not supported', flush=True)
