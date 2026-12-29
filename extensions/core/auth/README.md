# Optional authentication

Select core-auth with core-secrets. Installation alone leaves authentication
unchanged. Debian Core 1.1.0-9 advertises account-auth. With a separate
per-disk grant, the host requests pam-commands. This activates per-command
sudo for dev, chsh and chfn without routing interactive logins through PAM.
The app protects newly opened terminals separately. Never grant a guest
login request based on a command approval.

Activation checks the Debian 13 chsh and chfn profiles, preserves the shell,
root, account and session checks and inserts a single authentication line in
each. No shared PAM files are edited. Other users keep the Debian stack.
Only dev on a local Kotux terminal may request a device decision. The host
must enforce a separate grant for the new account operations. A refusal is
final for that request. PAM does not supply a reusable password.

The legacy pam-on command still serves older clients. Migrating an existing
pam-enabled disk requires explicit approval in Secrets, then a cold boot
to retire the old login supervisor. Recovery must remove only the managed
marker, exact PAM lines and matching sudoers link, even with a damaged
helper. See core/secrets/README.md for the offline package suite.

Run bash core/tests/auth/upgrade.sh KEYRING.deb CODEC.deb CORE.deb for the
offline purge and rollback rehearsal. The app's signed transaction preserves
an opt-in only when the disk marker, managed init and local host grant agree.
