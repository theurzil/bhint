#!/usr/bin/env bash
set -eu

if (( $# != 0 )); then
    printf 'Usage: %s\n' "${0##*/}" >&2
    exit 2
fi
exec "$(dirname -- "${BASH_SOURCE[0]}")/install.sh" --remove
