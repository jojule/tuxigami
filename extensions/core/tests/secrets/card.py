#!/usr/bin/env python3
"""Throwaway software P-256 keys only. Exercises the actual GnuPG client and agent."""
import base64
import hashlib
import os
from pathlib import Path
import subprocess
import sys
import tempfile
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import ec, utils

sys.path.insert(0, str(Path(__file__).resolve().parents[2]/'secrets'))
import openpgp

# Fixed, intentionally public test vectors. Never used by the application.
sign = ec.derive_private_key(11, ec.SECP256R1())
decrypt = ec.derive_private_key(19, ec.SECP256R1())


def request(op, id, message):
    value = base64.b64decode(message)
    if op == 'pgpSign' and id == 'sign':
        algorithm = {32:hashes.SHA256(), 48:hashes.SHA384(), 64:hashes.SHA512()}[len(value)]
        der = sign.sign(value, ec.ECDSA(utils.Prehashed(algorithm)))
        return b''.join(v.to_bytes(32,'big') for v in utils.decode_dss_signature(der))
    if op == 'pgpDecrypt' and id == 'enc':
        return decrypt.exchange(ec.ECDH(), ec.EllipticCurvePublicKey.from_encoded_point(ec.SECP256R1(), value))
    raise ValueError()


def meta(key, name):
    data = key.public_key().public_bytes(serialization.Encoding.X962, serialization.PublicFormat.UncompressedPoint)
    return dict(id=name, point=base64.b64encode(data).decode(), created=1700000000)


def test():
    with tempfile.TemporaryDirectory(dir='/tmp') as tmp:
        home = Path(tmp)
        os.environ['GNUPGHOME'] = tmp
        gpg = ['gpg', '--no-options', '--homedir', tmp, '--batch', '--yes']
        user = 'Fixture <test@example.invalid>'
        raw = b'Tuxigami test\n'
        try:
            enrolled = Path(sys.argv[1]).read_bytes() if len(sys.argv) > 1 else None
            openpgp.setup(home, user, meta(sign,'sign'), meta(decrypt,'enc'), request, Path(__file__).resolve(), enrolled)
            subprocess.run(gpg + ['--list-secret-keys'], check=True)
            signed = subprocess.check_output(gpg + ['--sign'], input=raw, timeout=12)
            assert subprocess.check_output(gpg + ['--decrypt'], input=signed) == raw
            encrypted = subprocess.check_output(gpg + ['--trust-model','always','-r',user,'--encrypt'],input=raw)
            assert subprocess.check_output(gpg + ['--decrypt'],input=encrypted, timeout=12) == raw
            print('PASS GnuPG sign, verify, encrypt and decrypt')
        finally:
            subprocess.run(['gpgconf','--homedir',tmp,'--kill','gpg-agent'])
            if (home/'trace').exists():
                print((home/'trace').read_text()[-1300:])


if __name__ == '__main__':
    if '--server' in sys.argv or '--multi-server' in sys.argv:
        home = Path(os.environ['GNUPGHOME'])
        def note(text):
            with (home/'trace').open('a') as out:
                print(text, file=out)
        openpgp.card(home, request, note)
    else:
        test()
