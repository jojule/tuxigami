/* Tuxigami change to inflate.c, included before inflate().
 * Hand a complete stream to the kernel, which runs natively. Git passes most
 * objects of a pack this way: all input and room for all output in one call.
 * Returns 0 if zlib has to decode the stream itself. */
#include <errno.h>
#include <fcntl.h>
#include <stdatomic.h>
#include <unistd.h>
#include "kernel-inflate.h"

/* Git first asks for 20 or 32 bytes of some objects, to learn their size. The
 * kernel could not finish those streams. It pays off for any other. */
#define TX_KERNEL_MIN 33

static int tx_kernel(z_streamp strm, struct inflate_state *state) {
    /* Each open file decodes one stream at a time, and Git has threads.
     * 0 is a file not opened yet, -1 one in use, others are descriptors + 1. */
    static _Atomic int files[8], missing;
    int slot, file = -1, saved = errno, done;
    if (strm->avail_in < 8 || strm->avail_out < TX_KERNEL_MIN ||
        strm->avail_out > KERNEL_INFLATE_MAX || atomic_load(&missing)) return 0;
    for (slot = 0; slot < 8 && file < 0; slot++) file = atomic_exchange(&files[slot], -1);
    if (file < 0) return 0;
    slot--;
    if (!file) {
        file = open(KERNEL_INFLATE_PATH, O_RDWR | O_CLOEXEC) + 1;
        if (!file) {
            /* Too many files or decoders can pass. No such device cannot. */
            if (errno != EBUSY && errno != ENOMEM && errno != EMFILE &&
                errno != ENFILE && errno != EINTR) atomic_store(&missing, 1);
            atomic_store(&files[slot], 0);
            errno = saved;
            return 0;
        }
    }
    /* Git offers the rest of the pack. Compressed data is hardly ever longer
     * than what it holds, so let the kernel read no further than that. */
    unsigned most = strm->avail_out + strm->avail_out / 8 + 64;
    if (most > KERNEL_INFLATE_MAX) most = KERNEL_INFLATE_MAX;
    struct kernel_inflate r = {
        .src = (uintptr_t)strm->next_in, .dst = (uintptr_t)strm->next_out,
        .length = strm->avail_in > most ? most : strm->avail_in,
        .capacity = strm->avail_out
    };
    done = !ioctl(file - 1, KERNEL_INFLATE, &r);
    if (!done && (errno == ENOTTY || errno == EBADF)) atomic_store(&missing, 1);
    atomic_store(&files[slot], file);
    errno = saved;
    if (!done || r.consumed > strm->avail_in || r.produced > strm->avail_out) return 0;

    /* The state that zlib has after the last byte of a stream. */
    state->dmax = 1u << ((strm->next_in[0] >> 4) + 8);
    state->flags = 0;
    state->last = 1;
    state->mode = DONE;
    strm->next_in += r.consumed;
    strm->avail_in -= r.consumed;
    strm->total_in = r.consumed;
    strm->next_out += r.produced;
    strm->avail_out -= r.produced;
    strm->total_out = state->total = r.produced;
    strm->adler = state->check = r.adler;
    strm->data_type = 64;
#ifdef TX_TEST_COUNTER
    atomic_fetch_add(&tx_kernel_hits, 1);
#endif
    return 1;
}
