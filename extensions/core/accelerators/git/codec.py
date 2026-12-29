#!/usr/bin/env python3
"""Patch the pinned codec at source level. Refuse to guess at new versions."""
import argparse
from pathlib import Path
from hashlib import sha256
import tarfile

ROOT = Path(__file__).resolve().parents[3]
SOURCES = {
    'zlib-1.3.1': '9a93b2b7dfdac77ceba5a558a580e74667dd6fede4585b91eefb60f03b72df23',
    'zlib-ng-2.3.3': 'f9c65aa9c852eb8255b636fd9f07ce1c406f061ec19a2e7d508b318ca0c907d1',
}


def prepare(source, destination):
    name = source.name.removesuffix('.tar.gz')
    if sha256(source.read_bytes()).hexdigest() != SOURCES[name]:
        raise ValueError('Codec input does not match approved revision')
    with tarfile.open(source) as archive:
        archive.extractall(destination, filter='data')
    path = destination / name / 'inflate.c'
    contents = path.read_text()
    entry = 'int ZEXPORT inflate(z_streamp strm, int flush) {\n'
    start = '    if (state->mode == TYPE) '
    hook = '        case LEN_:\n'
    kernel = name == 'zlib-1.3.1'
    if contents.count(start) != 1 or contents.count(hook) != 1 or contents.count(entry) != kernel:
        raise ValueError('Review inflate state machine')
    prefix = '''/* Modified by Tuxigami for optional single-stream decoding on ARM64. */
#include "contract.h"
#ifdef TX_TEST_COUNTER
#include <stdatomic.h>
#include <stdio.h>
static _Atomic unsigned tx_hits, tx_kernel_hits;
__attribute__((destructor)) static void tx_report(void) {
    fprintf(stderr, "native-inflate=%u kernel-inflate=%u\\n",
            atomic_load(&tx_hits), atomic_load(&tx_kernel_hits));
}
#endif
'''
    conditions = '''    int tx_fresh = state->mode == HEAD && state->wrap == 5 &&
        state->wbits == 15 && !state->bits && !state->wsize && !state->havedict &&
        !strm->total_in && !strm->total_out && !state->head &&
        (flush == Z_NO_FLUSH || flush == Z_SYNC_FLUSH || flush == Z_FINISH);
'''
    if kernel:
        conditions += '    if (tx_fresh && tx_kernel(strm, state)) return Z_STREAM_END;\n'
        contents = contents.replace(entry, '#include "kernel.inc"\n\n' + entry) + '\n#include "children.inc"\n'
    path.write_text(prefix + contents.replace(start, conditions + start)
                    .replace(hook, hook + '#include "inflate.inc"\n'))
    (path.parent/'contract.h').write_bytes((ROOT/'protocol/inflate.h').read_bytes())
    (path.parent/'kernel-inflate.h').write_bytes((ROOT/'protocol/kernel-inflate.h').read_bytes())
    for part in ('inflate.inc', 'kernel.inc', 'children.inc'):
        (path.parent/part).write_bytes(Path(__file__).with_name(part).read_bytes())


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('source', type=Path)
    parser.add_argument('destination', type=Path)
    args = parser.parse_args()
    prepare(args.source, args.destination)
