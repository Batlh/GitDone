"""Reusable trusted-code interpreter entry point, to run ONLY in a worker process."""
from __future__ import annotations

import sys
import traceback


def execute_trusted(source: str) -> int:
    """Execute trusted learner code in an isolated *lifecycle*, not a security sandbox.

    The caller must be a dedicated, disposable process with its own stdin/out/err,
    never the app's GUI process. Python imports and builtins are not restricted.
    """
    namespace = {"__name__": "__main__", "__file__": "<learner>"}
    try:
        compiled = compile(source, "<learner>", "exec")
        exec(compiled, namespace, namespace)
    except SystemExit as exc:
        if exc.code is None:
            return 0
        if isinstance(exc.code, int):
            return exc.code if 0 <= exc.code <= 125 else 1
        print(exc.code, file=sys.stderr)
        return 1
    except BaseException:
        traceback.print_exc()
        return 1
    return 0


if __name__ == "__main__":
    # Match the Android text-stream contract on Windows hosts too.
    sys.stdout.reconfigure(encoding="utf-8", newline="\n")
    sys.stderr.reconfigure(encoding="utf-8", newline="\n")
    if len(sys.argv) != 2:
        raise SystemExit("expected exactly one trusted source argument")
    raise SystemExit(execute_trusted(sys.argv[1]))
