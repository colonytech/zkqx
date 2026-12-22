#!/bin/sh
set -eu
d=$(mktemp -d)
trap 'rm -rf "$d"' EXIT
mkdir "$d/a" "$d/b"
node -e "process.stdout.write(require('node:crypto').randomBytes(32))" > "$d/seed"
node clock.mjs b "$d/seed" "$d/b"
node clock.mjs a "$d/seed" "$d/a"
node tools/compare.mjs "$d/a" "$d/b"
