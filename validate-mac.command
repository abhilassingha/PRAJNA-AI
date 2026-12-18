#!/bin/sh
# Use a native Python already installed on this Mac. No system packages are changed.
set -eu
umask 077
cd "$(dirname "$0")"
if [ "$(uname -s)" != Darwin ]; then
    echo 'Native validation requires macOS. No Mac results were recorded.' >&2
    exit 1
fi
if [ -n "${PRAJNA_PYTHON:-}" ]; then
    exec "$PRAJNA_PYTHON" -m scripts.validate_mac
fi
for candidate in python3.11 .venv/bin/python python3; do
    if command -v "$candidate" >/dev/null 2>&1 &&
       "$candidate" -c 'import sys; sys.exit(sys.version_info[:2] != (3,11))' 2>/dev/null; then
        exec "$candidate" -m scripts.validate_mac
    fi
done
echo 'Install native CPython 3.11, then retry from Terminal. See MAC_SETUP_GUIDE.md.' >&2
exit 1
