"""Exercise OpenSSH and Git against the packaged guest agent and fixture provider."""
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.asymmetric import ec, ed25519, padding, rsa, utils
from cryptography.hazmat.primitives.serialization import Encoding, PublicFormat
from pathlib import Path
from importlib.machinery import SourceFileLoader
import os
import contextlib
import io
import json
import sys
import base64
import subprocess as sp
import socket
import time
import threading

assert Path('/.dockerenv').exists()
agent = SourceFileLoader('agent', '/usr/lib/tuxigami/keyring/credentials.py').load_module()
fixture = {key:ec.generate_private_key(ec.SECP256R1()) for key in ['SSH','Git signing']}
rows = [dict(id=k, purpose=k, name=k, point=agent.b64(v.public_key().public_bytes(Encoding.X962,PublicFormat.UncompressedPoint)))
        for k,v in fixture.items()]
fixture['RSA'] = rsa.generate_private_key(public_exponent=65537, key_size=2048)
rsa_public = fixture['RSA'].public_key()
rows.append(dict(id='RSA', purpose='SSH', name='Card', sshAlgorithm='ssh-rsa',
                 point=agent.b64(rsa_public.public_numbers().n.to_bytes(256, 'big'))))


def cli(*args):
    previous = sys.argv
    sys.argv = ['tuxigami', *args]
    try:
        with contextlib.redirect_stdout(io.StringIO()) as output:
            agent.main()
        return output.getvalue()
    finally:
        sys.argv = previous


agent.keys = lambda: []
assert 'No SSH or Git keys shared' in cli('keyring', 'status')
assert cli('ssh', 'list') == ''
agent.keys = lambda: rows
assert json.loads(cli('keyring', 'identities', '--json')) == rows
calls = []


def request(op, id, message, **extra):
    data = base64.b64decode(message)
    if op == 'git':
        assert id == 'Git signing' and data.startswith(b'SSHSIG' + agent.blob(b'git'))
    elif op == 'ssh':
        assert id in ('SSH', 'RSA')
        host, proof = [base64.b64decode(extra[k]) for k in ('host','proof')]
        algorithm, point, rest = agent.fields(host,2)
        assert not rest and algorithm == b'ssh-ed25519'
        sigalg, sig, rest = agent.fields(proof,2)
        assert not rest and sigalg == algorithm
        session, tail = agent.fields(data,1)
        ed25519.Ed25519PublicKey.from_public_bytes(point).verify(sig,session)
        assert tail.startswith(b'2'+agent.blob(b'dev'))
    else:
        raise ValueError()
    if id == 'RSA':
        algorithm = extra['rsaSignature']
        calls.append(algorithm)
        digest = {'rsa-sha2-256': hashes.SHA256(), 'rsa-sha2-512': hashes.SHA512()}[algorithm]
        sig = fixture[id].sign(data, padding.PKCS1v15(), digest)
        return agent.blob(algorithm.encode()) + agent.blob(sig)
    assert 'rsaSignature' not in extra
    calls.append(op)
    def mpint(n):
        return agent.blob(n.to_bytes((n.bit_length()+8)//8,'big'))
    sig = fixture[id].sign(data, ec.ECDSA(hashes.SHA256()))
    return agent.blob(agent.ALG) + agent.blob(b''.join(mpint(x) for x in utils.decode_dss_signature(sig)))


agent.request = request
os.environ['SSH_AUTH_SOCK'] = agent.SOCKET
device = agent.Agent()
assert device.answer(b'\x1b' + agent.blob(b'session-bind@openssh.com') + agent.blob(b'')*3 + b'\x01') == b'\x05'
assert device.answer(b'\x0b') == b'\x05'
threading.Thread(target=agent.serve,daemon=True).start()
for i in range(100):
    if Path(agent.SOCKET).exists(): break
    time.sleep(.02)
os.environ['SSH_AUTH_SOCK'] = '/other'
assert 'export SSH_AUTH_SOCK=' + agent.SOCKET in cli('keyring', 'status')
os.environ['SSH_AUTH_SOCK'] = agent.SOCKET
assert 'SSH agent socket: ' + agent.SOCKET in cli('keyring', 'status')
keys = sp.check_output(['ssh-add','-L']).splitlines()
assert len(keys) == 3
assert keys[2] == rsa_public.public_bytes(Encoding.OpenSSH, PublicFormat.OpenSSH) + b' Card'
assert cli('ssh', 'public', 'Card').strip().encode() == keys[2]
assert keys[2] + b' SSH' in cli('ssh', 'list').encode()
Path('/tmp/rsa.pub').write_bytes(keys[2]+b'\n')
Path('/tmp/git.pub').write_bytes(keys[1]+b'\n')
Path('/tmp/signers').write_bytes(b'dev '+keys[1]+b'\n')
raw = b'Git signing fixture'
signature = sp.check_output(['ssh-keygen','-Y','sign','-f','/tmp/git.pub','-n','git'], input=raw)
Path('/tmp/sig').write_bytes(signature)
sp.run(['ssh-keygen','-Y','verify','-f','/tmp/signers','-I','dev','-n','git','-s','/tmp/sig'],input=raw,check=True)
assert calls == ['git']
Path('/etc/ssh/fixture.pub').write_bytes(keys[0]+b'\n'+keys[2]+b'\n')
Path('/etc/ssh/fixture.pub').chmod(0o644)
sp.run(['passwd','-d','dev'],check=True)
sp.run(['ssh-keygen','-A'],check=True)
sshd = sp.Popen(['/usr/sbin/sshd','-D','-e','-f','/dev/null','-h','/etc/ssh/ssh_host_ed25519_key',
                 '-o','ListenAddress=127.0.0.1','-o','PasswordAuthentication=no','-o','AuthorizedKeysFile=/etc/ssh/fixture.pub'])
try:
    time.sleep(.4)
    out = sp.check_output(['ssh','-F','/dev/null','-o','BatchMode=yes','-o','StrictHostKeyChecking=accept-new',
                           '-o','UserKnownHostsFile=/tmp/known','dev@127.0.0.1','id -un'],timeout=8)
    assert out == b'dev\n' and calls == ['git','ssh']
    for algorithm in ('rsa-sha2-256', 'rsa-sha2-512'):
        out = sp.check_output(['ssh','-F','/dev/null','-o','BatchMode=yes','-o','IdentitiesOnly=yes',
                               '-i','/tmp/rsa.pub','-o','PubkeyAcceptedAlgorithms=' + algorithm,
                               '-o','UserKnownHostsFile=/tmp/known','dev@127.0.0.1','id -un'],timeout=8)
        assert out == b'dev\n' and calls[-1] == algorithm
    assert calls == ['git', 'ssh', 'rsa-sha2-256', 'rsa-sha2-512']
finally:
    sshd.terminate()
    sshd.wait()
print('PASS ssh-add, SSHSIG git, forwarding rejection and P-256 and RSA-2048 SHA-2 OpenSSH login with server proof')
