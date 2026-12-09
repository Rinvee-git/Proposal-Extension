#!/bin/sh
set -eu
# Windows bind mounts can appear world-writable; MySQL ignores such config files.
cp /etc/proposal/low-memory.cnf /etc/mysql/conf.d/low-memory.cnf
chmod 0644 /etc/mysql/conf.d/low-memory.cnf
exec /usr/local/bin/docker-entrypoint.sh "$@"
