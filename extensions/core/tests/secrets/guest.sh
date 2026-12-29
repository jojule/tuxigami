#!/bin/bash
# Disposable offline Debian trixie test container only.
set -euo pipefail
export PYTHONDONTWRITEBYTECODE=1
test -f /.dockerenv
dpkg -i /tmp/core.deb
doc=/usr/share/doc/tuxigami-extensions-core/copyright
grep -Fxq 'Copyright (c) 2026 Joonas Lehtinen' "$doc"
grep -Fxq 'Core CLI' "$doc"
grep -Fxq 'Secrets' "$doc"
grep -Fxq 'Release v1.0.3' "$doc"
if grep -Eq 'Private import|pending .*review|Copyright .* Tuxigami$' "$doc"; then exit 1; fi
for pair in 'device.py:Device commands' 'login:Linux authentication'; do
    if [[ -f /usr/lib/tuxigami/keyring/${pair%%:*} ]]; then
        grep -Fxq "${pair#*:}" "$doc"
    elif grep -Fxq "${pair#*:}" "$doc"; then exit 1; fi
done
# The private npm trial is installed separately, even when building both packages.
test ! -e /usr/lib/tuxigami/npm-tar
tuxigami --help | grep 'keyring status'
tuxigami help ssh | grep 'public NAME'
for cmd in llm speak shortcut; do
    if tuxigami "$cmd" --help; then exit 1; fi
done
test "$(dpkg-query -W -f='${Version}' tuxigami-extensions-core)" = "1:$VERSION"
dpkg --compare-versions "1:$VERSION" gt 1.2.0-17
test "$(tuxigami --version)" = "tuxigami $VERSION"
python3 -IB core/tests/cli/dispatch.py
if [[ -f /usr/lib/tuxigami/keyring/device.py ]]; then
    tuxigami --help | grep 'share ITEM'
    tuxigami help mail | grep -- '--attach'
    for cmd in suspend halt; do
        tuxigami --help | grep -E "^  $cmd +"
    done
    tuxigami help suspend | grep 'immediately'
    if tuxigami help suspend | grep -qi 'confirm'; then exit 1; fi
    tuxigami help halt | grep 'Confirm in Tuxigami'
    python3 -IB core/tests/device/commands.py
    if tuxigami port open 2222; then exit 1; fi
else
    if tuxigami help share; then exit 1; fi
fi
lib=/usr/lib/tuxigami/keyring
test ! -e "$lib/llm.py"
(cd "$lib" && sha256sum -c checksums)
if "$lib/query"; then echo 'Accepted unhandled HINT' >&2; exit 1; fi
if tuxigami ssh list; then echo 'Accepted unavailable Keyring' >&2; exit 1; fi
useradd -m -s /bin/bash dev
mkdir -p /etc/kotux /run/sshd /run/tuxigami
if [[ -f $lib/device.py ]]; then
    runuser -u dev -- python3 -IB core/tests/device/browser-files.py
    runuser -u dev -- python3 -IB core/tests/device/relay.py
fi
# The first dev login can run before the socket exists. Keep other agents and root untouched.
profile=/etc/profile.d/tuxigami-keyring.sh
test ! -e /run/tuxigami/ssh-agent.sock
runuser -u dev -- env -u SSH_AUTH_SOCK sh -ec '. "$1"; test "$SSH_AUTH_SOCK" = /run/tuxigami/ssh-agent.sock' sh "$profile"
runuser -u dev -- env SSH_AUTH_SOCK=/other sh -ec '. "$1"; test "$SSH_AUTH_SOCK" = /other' sh "$profile"
env -u SSH_AUTH_SOCK sh -ec '. "$1"; test -z "${SSH_AUTH_SOCK:-}"' sh "$profile"
echo '# fixture' > /etc/kotux/init
if "$lib/configure" enable; then exit 1; fi
grep -q fixture /etc/kotux/init
unlink /etc/kotux/init
"$lib/configure" enable
test ! -e /etc/tuxigami/pam-enabled
if [[ -f $lib/pam_tuxigami.so ]]; then
    bash core/tests/auth/pam.sh
elif "$lib/configure" pam-on; then exit 1; fi
python3 core/tests/secrets/card.py
python3 core/tests/secrets/linked.py
runuser -u dev -- python3 -B core/tests/secrets/linked.py --settings
python3 core/tests/secrets/agent.py
dpkg --purge tuxigami-extensions-core
test ! -L /etc/kotux/init
test ! -e "$lib"
echo 'PASS install, decline, supervisor conflict, sudoers, recovery and purge'
