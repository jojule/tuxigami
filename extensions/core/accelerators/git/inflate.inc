/* Tuxigami change to inflate.c, included just inside case LEN_.
 * The guest has parsed the wrapper and final block's tables. It retains
 * those tables for inflateCopy/CodesUsed. The provider only accepts a
 * complete zlib stream, including a valid checksum. Never accelerate a
 * continuation, preset dictionary, partial flush or saved window. */
if (tx_fresh && state->last && state->flags == 0 && state->back == -1 &&
    put == strm->next_out && strm->avail_in && left >= 256 && left <= TX_Z_OUTPUT) {
    struct tx_inflate tx = {
        (uintptr_t)strm->next_in, (uintptr_t)put,
        strm->avail_in > TX_Z_INPUT ? TX_Z_INPUT : strm->avail_in, left
    };
    register uint64_t result __asm__("x0") = TX_INFLATE_V1;
    register uint64_t adler __asm__("x1") = (uintptr_t)&tx;
    register uint64_t size __asm__("x2") = sizeof tx;
    __asm__ volatile("hint #127" : "+r"(result), "+r"(adler) : "r"(size) : "memory");
    unsigned consumed = result >> 32, produced = (uint32_t)result;
    if (consumed >= 8 && consumed <= tx.length && produced <= left) {
        /* CHECK normally accounts for the final output before inf_leave.
         * Keeping out == left avoids a second checksum/window update. */
        next = strm->next_in + consumed;
        have = in - consumed;
        put += produced;
        left -= produced;
        out = left;
        strm->total_out = state->total = produced;
        strm->adler = state->check = (uint32_t)adler;
        state->back = -1;
        state->mode = DONE;
        INITBITS();
        ret = Z_STREAM_END;
#ifdef TX_TEST_COUNTER
        atomic_fetch_add(&tx_hits, 1);
#endif
        goto inf_leave;
    }
}
