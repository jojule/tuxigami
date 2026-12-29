# Secrets and the shared CLI

Build the builder and test stages of core/tests/secrets/Dockerfile as
tuxigami-keyring:builder and tuxigami-keyring:test (linux/arm64).
Run bash tools/debian/core.sh 1.1.0-9 and bash core/tests/secrets/test.sh 1.1.0-9.
Selecting core-auth includes optional sudo and account authentication. Passing a second argument
pointing to the matching codec .deb also includes the Git wrappers. Neither is
needed for the agent. Installation alone never activates an init hook or PAM.

The Core CLI dispatches requests to credentials.py or to the optional
core-device module. Both use the installed package version. The CLI
and device selections have separate tests and manifests. The Secrets
selection includes the shared CLI so the agent also works independently.
Apple consent and device permissions remain independent of package presence.
The keyring and query headers are shared wire definitions. No private key,
enrollment data or channel signing inputs belong in this package.

## Requesting a password

Pipe `tuxigami password request LABEL` to a trusted program that reads a
password from standard input. A terminal receives instructions before the
command contacts Keyring. To test the approval prompt and discard the result,
run `tuxigami password request LABEL >/dev/null`.

## Test lab

For an optional disposable lab, install core/tests/secrets/lab/lab under
/usr/local/bin, ssh-lab under /usr/local/lib and START.txt under /home/dev.
The SSH test uses the distribution's python3-paramiko and local pipes.
These fixtures are never installed in Core.

## YubiKey SSH authentication

After upgrading Core, restart Linux to load the new agent. It advertises
`supportsRSAForSSH` on list requests. An OpenPGP RSA-2048 authentication
slot uses the ssh-rsa public blob and the rsa-sha2-256 or rsa-sha2-512
signature selected by OpenSSH. Session binding and host approval still
apply. The agent declines legacy SHA-1 and conflicting signature flags.

## Existing YubiKey OpenPGP certificates

Allow one OpenPGP signing key, one OpenPGP decryption key, or both for the
disk. With a fresh ~/.gnupg-tuxigami, run `tuxigami gpg link public.asc`
using one public v4 certificate from `gpg --armor --export FINGERPRINT`.
Then select `export GNUPGHOME="$HOME/.gnupg-tuxigami"` and verify the
fingerprints with `gpg --card-status` and `gpg --list-secret-keys --with-subkey-fingerprint`.
The adapter supports RSA 2048/3072/4096, Ed25519 signing, Curve25519 decryption
and P-256. The app handles approval, PIN entry and card access.

Settings can also stage the public certificate and the approved OpenPGP
slot descriptions for this disk. The internal `gpg link --from-settings`
route uses the same matching and import checks without a Keyring request
while Settings is open. The metadata grants no access. Private operations
still require a live host grant and approval. The setup command signals
an occupied home with exit code 10, invalid input or mismatch with 11,
and I/O or GnuPG failure with 12.

Run `python3 -B core/tests/secrets/linked.py` with GnuPG, gpg-agent and
Python cryptography installed. The test uses disposable software keys.
