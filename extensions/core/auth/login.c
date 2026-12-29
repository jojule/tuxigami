// Invoked by PID 1 after setsid. Never setuid. The command is always passed
// through the supervisor's setpriv arguments, never parsed as shell text.
#include <security/pam_appl.h>
#include <security/pam_misc.h>
#include <sys/wait.h>
#include <unistd.h>
#include <string.h>
#include <stdlib.h>
#include <errno.h>
#include <stdio.h>
#include <termios.h>
int main(int argc, char **argv) {
    if (geteuid() != 0 || argc < 6 || strcmp(argv[1], "setpriv")) return 1;
    const char *user;
    if (!strcmp(argv[2], "--reuid=dev")) user = "dev";
    else if (!strcmp(argv[2], "--reuid=root")) user = "root";
    else return 1;
    char *tty = ttyname(0);
    struct pam_conv conv = {misc_conv, NULL};
retry: ;
    pam_handle_t *p = NULL;
    if (!tty || pam_start("tuxigami-login", user, &conv, &p) != PAM_SUCCESS) return 1;
    int rc = pam_set_item(p, PAM_TTY, tty);
    if (rc == PAM_SUCCESS) rc = pam_authenticate(p, PAM_DISALLOW_NULL_AUTHTOK);
    if (rc == PAM_SUCCESS) rc = pam_acct_mgmt(p, 0);
    if (rc == PAM_SUCCESS) rc = pam_setcred(p, PAM_ESTABLISH_CRED);
    int result = 1;
    if (rc == PAM_SUCCESS) {
        rc = pam_open_session(p, 0);
        if (rc == PAM_SUCCESS) {
            pid_t pid = fork();
            if (!pid) { execv("/usr/bin/setpriv", argv + 1); _exit(126); }
            int status;
            if (pid > 0) {
                int r;
                do { r = waitpid(pid, &status, 0); } while (r < 0 && errno == EINTR);
                if (r > 0 && WIFEXITED(status)) result = WEXITSTATUS(status);
            }
            pam_close_session(p, 0);
        }
        pam_setcred(p, PAM_DELETE_CRED);
    }
    pam_end(p, rc);
    if (rc != PAM_SUCCESS && isatty(STDIN_FILENO)) {
        tcflush(STDIN_FILENO, TCIFLUSH);
        fputs("Sign-in denied or unavailable. Unlock Tuxigami, then press Return to retry.\n"
              "For recovery use Settings → Secrets.\n", stderr);
        int c;
        while ((c = getchar()) != EOF && c != '\n' && c != '\r') {}
        if (c != EOF) goto retry;
    }
    return result;
}
