#!/bin/bash
# SPDX-License-Identifier: MIT
# Debian and Arch use the same component selection as the actual install.
set -euo pipefail
test -s LICENSE
grep -qx 'Copyright (c) 2026 Joonas Lehtinen' LICENSE
echo 'Tuxigami Core'
for component in secrets cli "$@"; do
    folder=core/$component
    test -s "$folder/NOTICE"
    # Deduplicate only byte-identical grants. A new license needs review.
    if ! sed -n '/^MIT License$/,$p' LICENSE | cmp -s - "$folder/LICENSE"; then
        echo "Review $component license before packaging" >&2
        exit 1
    fi
    printf '\n'
    cat "$folder/NOTICE"
done
printf '\n'
cat LICENSE
printf '\n'
test -s LICENSES/Kotux-supervisor.txt
cat LICENSES/Kotux-supervisor.txt
