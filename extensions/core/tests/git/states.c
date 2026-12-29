// Prints all that a program can see of a stream after each call. Compare the
// output with that of the distribution's libz. The number of table entries is
// left out, because the kernel does not report it.
#include <assert.h>
#include <stdio.h>
#include <string.h>
#include "zlib.h"

static unsigned char text[300000], encoded[320000], output[320000], dictionary[32768];

static void probe(int n, int flush, unsigned capacity, unsigned split) {
    z_stream s = {0};
    assert(inflateInit(&s) == Z_OK);
    for (int trial = 0; trial < 2; trial++) {
        if (trial) assert(inflateReset(&s) == Z_OK);
        s.next_in = encoded;
        s.avail_in = split ? split : (unsigned)n;
        s.next_out = output;
        s.avail_out = capacity;
        for (int i = 0; i < 3; i++) {
            int rc = inflate(&s, i ? Z_NO_FLUSH : flush);
            unsigned len = 0;
            assert(inflateGetDictionary(&s, dictionary, &len) == Z_OK);
            printf("%d %lu %lu %u %u %lu %d %ld %lu %u %lu %s\n", rc, s.total_in, s.total_out,
                   s.avail_in, s.avail_out, s.adler, s.data_type, inflateMark(&s),
                   crc32(0, output, s.total_out), len, crc32(0, dictionary, len), s.msg ? s.msg : "-");
            assert(s.next_in == encoded + s.total_in && s.next_out == output + s.total_out);
            z_stream copy = {0};
            assert(inflateCopy(&copy, &s) == Z_OK);
            assert(inflateEnd(&copy) == Z_OK);
            if (rc < 0 && rc != Z_BUF_ERROR) break;
            s.avail_out = sizeof output - s.total_out;
            s.avail_in = n - s.total_in;
        }
    }
    assert(inflateEnd(&s) == Z_OK);
}

int main(void) {
    static const int sizes[] = {0, 3, 63, 64, 240, 512, 4097, 19991, 32000, 65536, 300000};
    static const int levels[] = {0, 1, 6, 9};
    memcpy(text, "abc", 3);
    for (unsigned i = 3; i < sizeof text; i++) text[i] = 32 + (i * i / 11 + i % 31) % 60;
    for (unsigned k = 0; k < sizeof sizes / sizeof *sizes; k++) {
        for (unsigned l = 0; l < sizeof levels / sizeof *levels; l++) {
            unsigned long n = sizeof encoded;
            int size = sizes[k];
            assert(compress2(encoded, &n, text, size, levels[l]) == Z_OK);
            encoded[n] = 0x78; // What follows in a pack
            probe(n + 5, Z_NO_FLUSH, sizeof output, 0);
            probe(n, Z_FINISH, size, 0);
            probe(n, Z_FINISH, size + 1, 0);
            probe(n, Z_SYNC_FLUSH, sizeof output, 0);
            probe(n, Z_BLOCK, sizeof output, 0);
            probe(n, Z_TREES, sizeof output, 0);
            if (size) probe(n, Z_FINISH, size - 1, 0);
            probe(n, Z_NO_FLUSH, 300, 0);
            probe(n, Z_NO_FLUSH, sizeof output, 3);
            probe(n - 1, Z_FINISH, sizeof output, 0);
            encoded[n - 1] ^= 1;
            probe(n, Z_NO_FLUSH, sizeof output, 0);
        }
    }
}
