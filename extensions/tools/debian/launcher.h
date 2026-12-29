// Small per-process launchers. No system-wide loader changes or privilege.
#define _GNU_SOURCE
#include <errno.h>
#include <fcntl.h>
#include <limits.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/stat.h>
#include <unistd.h>
#include "query.h"

static int query(uint64_t tag) {
    register uint64_t status __asm__("x0") = TX_QUERY_V1;
    register uint64_t kind __asm__("x1") = tag;
    __asm__ volatile("hint #127" : "+r"(status), "+r"(kind) :: "x2", "x3", "memory");
    return status == 1;
}

// Capture identities only after activation verified the full digests.
// Changed or missing files drop straight back to the original program.
static int stamp(char *out, size_t length, const char *path) {
    struct stat st;
    if (stat(path, &st) || !S_ISREG(st.st_mode)) return -1;
    return snprintf(out, length, "%llu:%lld:%lld:%ld\n", (unsigned long long)st.st_ino,
        (long long)st.st_size, (long long)st.st_ctim.tv_sec, st.st_ctim.tv_nsec);
}
static int unchanged(const char *file, const char **paths, int save) {
    char data[2048];
    int used = 0;
    for (; *paths; paths++) {
        int n = stamp(data + used, sizeof data - used, *paths);
        if (n < 0 || n >= (int)sizeof data - used) return 0;
        used += n;
    }
    int fd = open(file, O_NOFOLLOW | O_CLOEXEC | (save ? O_CREAT | O_WRONLY | O_EXCL : O_RDONLY), 0600);
    if (fd < 0) return 0;
    char check[sizeof data];
    int ok = save ? write(fd, data, used) == used :
        read(fd, check, sizeof check) == used && !memcmp(check, data, used);
    return close(fd) == 0 && ok;
}
