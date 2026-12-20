#!/bin/sh
# Gives the calling uid a user name via nss_wrapper (ssh refuses to run without one).
if ! getent passwd "$(id -u)" >/dev/null; then
  NSS_WRAPPER_PASSWD="$HOME/.passwd"
  { cat /etc/passwd; printf 'tools:x:%s:%s:tools:%s:/bin/sh\n' "$(id -u)" "$(id -g)" "$HOME"; } > "$NSS_WRAPPER_PASSWD"
  export NSS_WRAPPER_PASSWD NSS_WRAPPER_GROUP=/etc/group LD_PRELOAD=libnss_wrapper.so
fi
exec "$@"
