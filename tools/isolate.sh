#!/bin/sh
# run from the repo root. give each machine a copy of the same fresh
# 32-byte seed before starting either role. output stays on its own host.
set -eu
umask 077
role=${1:?use a or b}
out=${2:?choose a new output directory}
case "$role" in a|b) ;; *) exit 2 ;; esac
test "$(wc -c < .build/seed | tr -d ' ')" = 32
mkdir "$out"
out=$(cd "$out" && pwd)
case "$(uname -s)" in
  Darwin)
    exec /usr/bin/sandbox-exec -p '(version 1)(allow default)(deny network*)' \
      "$(command -v node)" clock.mjs "$role" .build/seed "$out" ;;
  Linux)
    exec bwrap --unshare-net --die-with-parent --ro-bind /usr /usr \
      --symlink usr/bin /bin --symlink usr/lib /lib --symlink usr/lib64 /lib64 \
      --dev /dev --proc /proc --ro-bind "$PWD" /app --chdir /app \
      --bind "$out" /out /bin/sh -ec '
        cat /proc/net/dev
        /usr/bin/node clock.mjs "$1" .build/seed /out
        cat /proc/net/dev
      ' run "$role" ;;
  *) echo "unsupported isolation environment" >&2; exit 2 ;;
esac
