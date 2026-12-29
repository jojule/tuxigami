#!/usr/bin/env python3
"""Existing OpenPGP certificates with disposable, software-only card slots."""
import base64
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile

from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import ed25519, padding, rsa, utils, x25519

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parents[2]/'secrets'))
import openpgp
from openpgp import frame, mpi, packet, sub, u

DATE = 1700000000
USER = b'Existing certificate <existing@example.invalid>'


def sign(key, digest):
    if isinstance(key, ed25519.Ed25519PrivateKey):
        return key.sign(digest)
    algo = {32: hashes.SHA256(), 48: hashes.SHA384(), 64: hashes.SHA512()}[len(digest)]
    return key.sign(digest, padding.PKCS1v15(), utils.Prehashed(algo))


def identity(algo, bits=2048):
    if algo == 'rsa':
        key = rsa.generate_private_key(public_exponent=65537, key_size=bits)
        point = u(key.public_key().public_numbers().n, bits // 8)
        body = b'\x01' + mpi(point) + mpi(b'\x01\x00\x01')
    else:
        ed = algo == 'ed25519'
        key = (ed25519.Ed25519PrivateKey if ed else x25519.X25519PrivateKey).generate()
        point = key.public_key().public_bytes(serialization.Encoding.Raw, serialization.PublicFormat.Raw)
        body = bytes.fromhex('16092B06010401DA470F01' if ed else '120A2B060104019755010501')
        body += mpi(b'\x40' + point) + (b'' if ed else b'\x03\x01\x08\x07')
    body = b'\x04' + u(DATE) + body
    fpr = hashlib.sha1(frame(body)).digest()
    return key, point, body, fpr


def certificate(directory, algo, bits, sign_with_primary):
    # Cover signing primaries and offline primaries with bound signing subkeys.
    primary = identity(algo, bits) if sign_with_primary else identity('ed25519')

    def signature(signer, kind, flags, payload, extra=b''):
        key, _, body, fpr = signer
        fields = sub(33, b'\x04' + fpr) + sub(2, u(DATE)) + sub(27, bytes([flags])) + extra
        if kind == 19:
            fields += sub(11, b'\x09\x08\x07') + sub(21, b'\x08\x0a\x09') + sub(30, b'\x01')
        header = bytes([4, kind, body[5], 8]) + u(len(fields), 2) + fields
        digest = hashlib.sha256(frame(primary[2]) + payload + header + b'\x04\xff' + u(len(header))).digest()
        sig = sign(key, digest)
        values = mpi(sig) if body[5] == 1 else mpi(sig[:32]) + mpi(sig[32:])
        issuer = sub(16, fpr[-8:])
        return header + u(len(issuer), 2) + issuer + digest[:2] + values

    public = packet(6, primary[2]) + packet(13, USER)
    public += packet(2, signature(primary, 19, 3 if sign_with_primary else 1, b'\xb4' + u(len(USER)) + USER))
    entries = []
    for op, purpose, algorithm in [('pgpSign', 'OpenPGP', algo),
                                    ('pgpDecrypt', 'OpenPGP decryption', 'cv25519' if algo == 'ed25519' else algo)]:
        slot = primary if sign_with_primary and op == 'pgpSign' else identity(algorithm, bits)
        key, point, body, fpr = slot
        if slot is not primary:
            back = sub(32, signature(slot, 25, 0, frame(body))) if op == 'pgpSign' else b''
            public += packet(14, body) + packet(2, signature(primary, 24, 2 if back else 12, frame(body), back))
        entries.append(dict(id=op, purpose=purpose, cardAlgorithm=algorithm, cardFingerprint=fpr.hex().upper(),
                            point=base64.b64encode(point).decode(), created=DATE))
        (directory/op).write_bytes(key.private_bytes(serialization.Encoding.DER, serialization.PrivateFormat.PKCS8,
                                                     serialization.NoEncryption()))
    return public, entries


def request(op, id, message):
    assert op == id and op in ('pgpSign', 'pgpDecrypt')
    key = serialization.load_der_private_key((Path(os.environ['GNUPGHOME']).parent/op).read_bytes(), None)
    value = base64.b64decode(message, validate=True)
    if op == 'pgpSign':
        return sign(key, value)
    if isinstance(key, x25519.X25519PrivateKey):
        return key.exchange(x25519.X25519PublicKey.from_public_bytes(value))
    return key.decrypt(value, padding.PKCS1v15())


def test(algo, bits=2048, program=Path(__file__).resolve(), only=None):
    with tempfile.TemporaryDirectory(dir='/tmp', prefix='tx-card-existing-') as temp:
        directory = Path(temp)
        home = directory/'home'
        os.environ['GNUPGHOME'] = str(home)
        gpg = ['gpg', '--no-options', '--homedir', str(home), '--batch', '--yes']
        public, entries = certificate(directory, algo, bits, only == 'pgpSign')
        path = directory/'public.gpg'
        path.write_bytes(public)
        if only:
            entries = [k for k in entries if k['id'] == only]
        try:
            for rejected in [public + packet(7, b'fake'), packet(5, b'fake'), public * 2, public[:-5]]:
                try:
                    openpgp.public_packets(rejected)
                    raise AssertionError('Invalid public export accepted')
                except ValueError:
                    pass
            for bad in (dict(entries[0], cardFingerprint='0'*40), dict(entries[0], point='AAAA')):
                try:
                    openpgp.link(home, path, [bad], program)
                    raise AssertionError('Mismatched slot accepted')
                except ValueError as e:
                    assert 'matches' in str(e), e
                assert not home.exists()
            # Encrypt before linking and verify new signatures against the
            # original certificate in a separate, public-only GnuPG home.
            source = directory/'original'
            source.mkdir(mode=0o700)
            original = ['gpg', '--no-options', '--homedir', str(source), '--batch', '--no-autostart']
            subprocess.run(original + ['--quiet', '--import'], input=public, check=True)
            armor = ['--armor'] if algo == 'ed25519' else []
            path.write_bytes(subprocess.check_output(original + armor + ['--export']))
            raw = b'Existing key test\n'
            if only != 'pgpSign':
                encrypted = subprocess.check_output(original + ['--trust-model', 'always', '-r', USER.decode(),
                                                                '--encrypt'], input=raw, timeout=15)
            openpgp.link(home, path, entries, program)
            before = (home/'tuxigami-card.json').read_bytes()
            try:
                openpgp.link(home, path, entries, program)
                raise AssertionError('Reused a populated GnuPG home')
            except ValueError as e:
                assert 'fresh GnuPG home' in str(e)
            assert (home/'tuxigami-card.json').read_bytes() == before
            linked = json.loads((home/'tuxigami-card.json').read_text())
            assert [k['fpr'] for k in linked] == [k['cardFingerprint'] for k in entries]
            if only != 'pgpDecrypt':
                for digest in ['SHA256', 'SHA384', 'SHA512']:
                    signed = subprocess.check_output(gpg + ['--digest-algo', digest, '--sign'], input=raw, timeout=15)
                    out = subprocess.check_output(original + ['--status-fd', '1', '--verify'], input=signed, timeout=15)
                    assert b'VALIDSIG ' + entries[0]['cardFingerprint'].encode() in out
            if only != 'pgpSign':
                assert subprocess.check_output(gpg + ['--decrypt'], input=encrypted, timeout=15) == raw
            print('PASS existing', algo, bits if algo == 'rsa' else 'cv25519', only or 'sign and decrypt')
        finally:
            if home.is_dir():
                subprocess.run(['gpgconf', '--homedir', home, '--kill', 'gpg-agent'], check=True)
    assert not directory.exists()


def settings():
    # Exercise the installed CLI without a live host or a Keyring list request.
    assert Path('/.dockerenv').exists() and os.getuid() != 0
    with tempfile.TemporaryDirectory(dir='/tmp', prefix='tx-wizard-') as temp:
        root = Path(temp)
        home = root/'.gnupg-tuxigami'
        env = dict(os.environ, HOME=temp, GNUPGHOME=str(home))
        public, entries = certificate(root, 'rsa', 3072, False)
        path, rows = root/'certificate', root/'keys'
        path.write_bytes(public)
        command = ['/usr/bin/tuxigami', 'gpg', 'link', '--from-settings', path, rows]

        def link(keys, expected):
            rows.write_text(json.dumps(keys))
            result = subprocess.run(command, env=env, timeout=20)
            assert result.returncode == expected, result.returncode

        try:
            link([], 11)
            link([entries[0], dict(entries[1], purpose='SSH')], 11)
            link([dict(entries[0], id='')], 11)
            link([entries[0], dict(entries[1], cardFingerprint='0'*40)], 11)
            assert not home.exists()
            link(entries, 0)
            before = (home/'tuxigami-card.json').read_bytes()
            assert [k['fpr'] for k in json.loads(before)] == [k['cardFingerprint'] for k in entries]
            link(entries[:1], 10)
            assert before == (home/'tuxigami-card.json').read_bytes()
            subprocess.run(['tuxigami', 'gpg', 'status'], env=env, check=True, timeout=10)
        finally:
            if home.is_dir():
                subprocess.run(['gpgconf', '--homedir', home, '--kill', 'gpg-agent'], check=True)
    assert not root.exists()
    print('PASS Settings public certificate setup, mismatched keys and populated home protection')


if __name__ == '__main__':
    if '--settings' in sys.argv:
        settings()
    elif '--server' in sys.argv or '--multi-server' in sys.argv:
        openpgp.card(Path(os.environ['GNUPGHOME']), request)
    else:
        test('ed25519')
        test('rsa')
        test('ed25519', only='pgpSign')
        test('rsa', only='pgpSign')
        test('rsa', only='pgpDecrypt')
