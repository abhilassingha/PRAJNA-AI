#!/bin/sh
# Launch the existing local Streamlit workspace, including SAFE.
set -eu
cd "$(dirname "$0")"
umask 077
PYTHON="${PRAJNA_PYTHON:-.venv/bin/python}"
if [ ! -x "$PYTHON" ]; then
    echo 'Create the Python 3.11 environment first. See MAC_SETUP_GUIDE.md.' >&2
    exit 1
fi
"$PYTHON" - <<'PY'
import platform
import sys
from importlib.metadata import version, PackageNotFoundError

print(platform.platform(), platform.machine(), "Python", platform.python_version())
if sys.version_info[:2] != (3, 11):
    sys.exit("Use Python 3.11 for the tested dependency pins.")
try:
    import psutil
    memory = psutil.virtual_memory()
    print(f"Memory {memory.total / 2**30:.1f} GiB total, {memory.available / 2**30:.1f} GiB available")
except ImportError:
    pass
try:
    for name in ("streamlit", "pillow", "numpy", "reportlab", "defusedxml"):
        print(name, version(name))
except PackageNotFoundError:
    sys.exit("Missing SAFE dependency. See MAC_SETUP_GUIDE.md.")
PY
exec "$PYTHON" -m streamlit run app.py --server.address=127.0.0.1 --server.headless=true "$@"
