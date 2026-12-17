"""Serialize CPU inference and retain at most one loaded model across sessions."""

import gc
import threading
from functools import wraps

lock = threading.RLock()
_active = None


def exclusive(loader):
    @wraps(loader)
    def load():
        global _active
        with lock:
            if _active is None or _active[0] is not loader:
                # Drop the previous network before allocating the next one.
                if _active is not None:
                    _active = None
                    gc.collect()  # Torch modules can retain cyclic references.
                _active = (loader, loader())
            return _active[1]

    return load
