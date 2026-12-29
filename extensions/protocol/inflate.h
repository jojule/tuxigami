#pragma once
#include <stdint.h>
#define TX_INFLATE_V1 UINT64_C(0x54585a4c49420001)
#define TX_Z_INPUT (64u * 1024u)
#define TX_Z_OUTPUT (256u * 1024u)

// Inflate: x1=address, x2=sizeof request. One complete, checksum-verified
// zlib stream. x0=consumed<<32 | produced, x1=Adler-32. On failure no
// writes, x0=UINT64_MAX. Trailing bytes belong to the caller.
struct tx_inflate {
    uint64_t src, dst;
    uint32_t length, capacity;
};
_Static_assert(sizeof(struct tx_inflate) == 24, "inflate v1");
