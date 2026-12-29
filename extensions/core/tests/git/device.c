// Stands in for /dev/kotux-inflate, so that the companion can be tested on any
// ARM64 Linux. DEVICE=missing hides it. DEVICE=N fails every Nth call after it
// has scribbled on the output, as the real one may. DEVICE_LOG gets the counts.
#define _GNU_SOURCE
#include <dlfcn.h>
#include <errno.h>
#include <fcntl.h>
#include <stdarg.h>
#include <stdatomic.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <unistd.h>
#include "kernel-inflate.h"
#include "zlib.h"

static _Atomic char mine[4096];
static _Atomic unsigned calls, good, failed;

int open(const char *path, int flags, ...) {
    va_list list;
    va_start(list, flags);
    int mode = va_arg(list, int);
    va_end(list);
    int (*next)(const char *, int, ...) = dlsym(RTLD_NEXT, "open");
    if (strcmp(path, KERNEL_INFLATE_PATH)) return next(path, flags, mode);
    const char *how = getenv("DEVICE");
    if (how && !strcmp(how, "missing")) { errno = ENOENT; return -1; }
    int fd = next("/dev/null", flags);
    if (fd >= 0 && fd < (int)sizeof mine) mine[fd] = 1;
    return fd;
}

int ioctl(int fd, unsigned long command, ...) {
    va_list list;
    va_start(list, command);
    void *arg = va_arg(list, void *);
    va_end(list);
    int (*next)(int, unsigned long, ...) = dlsym(RTLD_NEXT, "ioctl");
    if (command != KERNEL_INFLATE) return next(fd, command, arg);
    if (fd < 0 || fd >= (int)sizeof mine || !mine[fd]) { errno = ENOTTY; return -1; }
    struct kernel_inflate *r = arg;
    const char *how = getenv("DEVICE");
    unsigned call = ++calls, every = how ? atoi(how) : 0;
    if (every && call % every == 0) {
        static const int codes[] = {EAGAIN, EBADMSG, ENOSPC, EINTR, EFAULT};
        memset((void *)(uintptr_t)r->dst, 0xa5, r->capacity);
        r->consumed = r->produced = 77;
        failed++;
        errno = codes[call / every % 5];
        return -1;
    }
    // One byte more than fits shows whether the stream goes on.
    unsigned char spare;
    z_stream z = {.next_in = (void *)(uintptr_t)r->src, .avail_in = r->length,
                  .next_out = (void *)(uintptr_t)r->dst, .avail_out = r->capacity};
    inflateInit(&z);
    int status = inflate(&z, Z_NO_FLUSH);
    if (status == Z_OK && !z.avail_out) {
        z.next_out = &spare;
        z.avail_out = 1;
        status = inflate(&z, Z_NO_FLUSH);
        if (!z.avail_out) status = Z_BUF_ERROR;
    }
    r->consumed = z.total_in;
    r->produced = z.total_out;
    r->adler = z.adler;
    inflateEnd(&z);
    if (status == Z_STREAM_END) { good++; return 0; }
    failed++;
    errno = EBADMSG;
    return -1;
}

__attribute__((destructor)) static void report(void) {
    const char *log = getenv("DEVICE_LOG");
    int fd = calls && log ? open(log, O_WRONLY | O_CREAT | O_APPEND, 0666) : -1;
    if (fd >= 0) {
        dprintf(fd, "%s %u %u\n", program_invocation_short_name, good, failed);
        close(fd);
    }
}
