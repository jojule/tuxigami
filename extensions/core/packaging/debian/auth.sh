# Sourced by secrets.sh in the offline package builder.
"${cc[@]}" -shared -fPIC core/auth/pam.c -lpam -o "$lib/pam_tuxigami.so"
"${cc[@]}" core/auth/login.c -lpam -lpam_misc -o "$lib/login"
install -Dm440 core/auth/sudoers "$lib/sudoers"
for service in login sudo; do
    install -Dm644 core/auth/pam.conf "$root/etc/pam.d/tuxigami-$service"
done
# Only advertise account authentication in the Debian build.
touch "$lib/account-auth"
depends+=', libpam0g'
