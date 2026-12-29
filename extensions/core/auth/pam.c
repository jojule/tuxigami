// Authentication only. Account, session, and sudoers rules still apply.
#define PAM_SM_AUTH
#include <security/pam_modules.h>
#include <security/pam_ext.h>
#include <sys/random.h>
#include <errno.h>
#include <poll.h>
#include <unistd.h>
#include <string.h>
#include <stdio.h>
#include <fcntl.h>
#include "keyring.h"

static const char *item(pam_handle_t *p, int type) {
    const void *value = NULL;
    return pam_get_item(p, type, &value) == PAM_SUCCESS ? value : NULL;
}

PAM_EXTERN int pam_sm_authenticate(pam_handle_t *p, int flags, int argc, const char **argv) {
    const char *service = item(p, PAM_SERVICE), *user = item(p, PAM_USER);
    const char *remote = item(p, PAM_RHOST), *tty = item(p, PAM_TTY);
    if (!service || !user) return PAM_AUTH_ERR;
    int account = !strcmp(service, "chsh") || !strcmp(service, "chfn");
    // Keep Debian's ordinary stack for every other user. Some shadow
    // utilities don't populate PAM_TTY. Require the actual local terminal.
    if (account && strcmp(user, "dev")) return PAM_IGNORE;
    if (remote && *remote) return PAM_AUTH_ERR;
    char local[128];
    if (account) {
        if (ttyname_r(STDIN_FILENO, local, sizeof local)) return PAM_AUTH_ERR;
        tty = local;
    }
    if (!tty) return PAM_AUTH_ERR;
    if (!strncmp(tty, "/dev/", 5)) tty += 5;
    if (strncmp(tty, "ttyP", 4) || !tty[4] || strspn(tty + 4, "0123456789") != strlen(tty + 4))
        return PAM_AUTH_ERR;
    const char *label = NULL;
    if (!strcmp(service, "tuxigami-login")) {
        if (!strcmp(user, "root")) label = "login/root";
        if (!strcmp(user, "dev")) label = "login/dev";
    }
    if (!strcmp(service, "tuxigami-sudo") && !strcmp(user, "dev")) label = "sudo/dev";
    if (account) label = !strcmp(service, "chsh") ? "chsh/dev" : "chfn/dev";
    if (!label) return PAM_AUTH_ERR;

    // Nonce binds this exact conversation. No reusable password or PAM_AUTHTOK.
    unsigned char random[24];
    char nonce[33];
    if (getrandom(random, sizeof random, 0) != sizeof random) return PAM_AUTH_ERR;
    const char *alphabet = "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/";
    for (int i = 0, j = 0; i < 24; i += 3) {
        unsigned n = random[i] << 16 | random[i+1] << 8 | random[i+2];
        for (int b = 18; b >= 0; b -= 6) nonce[j++] = alphabet[(n >> b) & 63];
    }
    nonce[32] = 0;
    struct {
        uint32_t version, op, offset, length, capacity, reserved;
        uint64_t resource;
        char body[160];
    } msg = {1, TX_KEYRING_OP, 32, 0, TX_KEYRING_LIMIT, 0, 0, {0}};
    msg.length = snprintf(msg.body, sizeof msg.body, "{\"op\":\"pam\",\"nonce\":\"%s\",\"label\":\"%s\"}", nonce, label);
    if (msg.length >= sizeof msg.body) return PAM_AUTH_ERR;
    int fd = open("/dev/kotux-services", O_RDWR | O_CLOEXEC | O_NOFOLLOW);
    if (fd < 0) return PAM_AUTHINFO_UNAVAIL;
    struct pollfd wait = {fd, POLLIN, 0};
    char response[TX_KEYRING_LIMIT];
    int ok = write(fd, &msg, 32 + msg.length) == 32 + msg.length &&
        poll(&wait, 1, 70000) == 1 && read(fd, response, sizeof response) == sizeof random &&
        !memcmp(response, random, sizeof random);
    close(fd);
    return ok ? PAM_SUCCESS : PAM_AUTH_ERR;
}

PAM_EXTERN int pam_sm_setcred(pam_handle_t *p, int flags, int argc, const char **argv) {
    return PAM_SUCCESS;
}
