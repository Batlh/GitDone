"""Fixed Android bridge loader. This module never executes learner source."""
import ctypes
import os
from pathlib import Path
from .languages import current_platform

_cached = None

class NativeBridge:
    def __init__(self):
        if current_platform() != "android":
            raise RuntimeError("Android-Service ist auf dieser Plattform nicht verfügbar.")
        library = Path(os.environ.get("GITDONE_BRIDGE_LIBRARY", ""))
        private = Path(os.environ.get("GITDONE_ANDROID_PRIVATE", ""))
        if not library.is_absolute() or library.name != "libgitdonebridge.so" or not private.is_absolute() or not private.is_dir():
            raise RuntimeError("Das Paket enthält keine initialisierte Android-Worker-Brücke.")
        self.private_root = private
        self.library = ctypes.CDLL(str(library))
        for name in ("api_version", "state", "stop", "release"):
            function = getattr(self.library, "gitdone_worker_" + name)
            function.argtypes = []
            function.restype = ctypes.c_int
        self.library.gitdone_worker_start.argtypes = [ctypes.c_char_p]
        self.library.gitdone_worker_start.restype = ctypes.c_int
        if self.library.gitdone_worker_api_version() != 1:
            raise RuntimeError("Unpassende Android-Worker-ABI.")
    def start(self, directory): return self.library.gitdone_worker_start(str(directory).encode("utf-8"))
    def state(self): return self.library.gitdone_worker_state()
    def stop(self): return self.library.gitdone_worker_stop()
    def release(self): return self.library.gitdone_worker_release()

def native_bridge():
    global _cached
    if _cached is None:
        _cached = NativeBridge()
    return _cached

def availability():
    try:
        bridge = native_bridge()
        if bridge.state() != 0:
            return False, "Der Android-Worker muss nach einem Lifecycle-Fehler neu gestartet werden."
        return True, ""
    except (OSError, RuntimeError, AttributeError) as error:
        return False, str(error)
