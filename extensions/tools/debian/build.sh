#!/bin/bash
# Inside the offline ARM64 container. Emit only the Debian archive on stdout.
set -euo pipefail
export LC_ALL=C TZ=UTC SOURCE_DATE_EPOCH=1767225600
[[ $(dpkg --print-architecture) == arm64 ]] && grep -q '^13\.' /etc/debian_version || exit 1
name=tuxigami-$COMPONENT
if [[ $COMPONENT == voice ]]; then
    name=tuxigami-extensions-voice
    [[ $(rustc -V) == "rustc 1.94.1 (e408947bf 2026-03-25)" ]] || exit 1
fi
base=/tmp/$name
lib=$base/usr/lib/tuxigami/$COMPONENT
doc=$base/usr/share/doc/$name
launch_flags=()
mkdir -p "$lib" "$doc" "$base/DEBIAN"
source recipe.sh >&2
printf '\n' >> "$doc/copyright"
cat LICENSE >> "$doc/copyright"
gcc -std=gnu11 -O2 -Wall -Wextra -Werror -Wl,-z,relro,-z,now -s "${launch_flags[@]}" \
    -DCOMPONENT=\"$COMPONENT\" launch.c -o "$lib/launch"
(cd "$lib"; sha256sum ./* >checksums)
cat > "$base/DEBIAN/control" <<EOF
Package: $name
Version: $VERSION
Architecture: arm64
Maintainer: Tuxigami <support@tuxigami.com>
Description: Tuxigami optional $COMPONENT accelerator companion
Depends: $depends
Section: utils
Priority: optional
EOF
if [[ $COMPONENT == voice ]]; then
    cat >> "$base/DEBIAN/control" <<EOF
X-Tuxigami-Voice-Manifest: $(cat voice/manifest.sha256)
X-Tuxigami-Voice-Commit: $(cat voice/commit)
Conflicts: tuxigami-voice
Replaces: tuxigami-voice
Provides: tuxigami-voice
EOF
fi
dpkg-deb --root-owner-group -Zxz -z5 --build "$base" "/tmp/$name.deb" >&2
cat "/tmp/$name.deb"
