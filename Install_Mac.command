#!/bin/sh
set -eu
root=$(CDPATH='' cd -P "$(/usr/bin/dirname "$0")" && pwd)
exec /bin/sh "$root/macos.sh" --install
