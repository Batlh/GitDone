"""Disposable Android service entry; parent owns completion and process death."""
import os
from pathlib import Path, PurePosixPath
import sys
import threading
import traceback
from android_worker.service import main


def require_android_worker(private, process_name):
    path = PurePosixPath(private)
    if not private or not path.is_absolute() or path.name != 'files':
        raise RuntimeError('Missing Android app-private worker context')
    expected = path.parent.name + ':gitdone_worker'
    if process_name != expected:
        raise RuntimeError('Refusing service entry outside the dedicated worker process')


def entrypoint():
    if sys.platform != 'android' and not hasattr(sys, 'getandroidapilevel'):
        return main()  # Host CLI contract; no Java VM to tear down.
    process_name = Path('/proc/self/cmdline').read_bytes().split(b'\0', 1)[0].decode('utf-8')
    require_android_worker(os.environ.get('ANDROID_PRIVATE', ''), process_name)
    fast_exit = os._exit
    try:
        main()  # Streams are closed and terminal status is atomically committed.
    except BaseException:
        traceback.print_exc()
        # An abnormal entry failure has no authorized completion acknowledgement.
        fast_exit(1)
    # SystemExit/Py_Exit invokes libc atexit destructors inside a JNI thread and
    # can tear down ART while JIT threads still run. Do not return into p4a.
    # The controller validates terminal status, requests Binder termination and
    # waits for death + unbind before accepting a result or allowing restart.
    threading.Event().wait()
    raise RuntimeError('Unreachable Android worker return')


if __name__ == '__main__':
    raise SystemExit(entrypoint())
