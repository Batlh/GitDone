# Worker contract v0.1

## Owner/controller and result
Single controller, one run at a time. Each start creates a new run ID and disposable process. No second start until previous worker has exited and stdout/stderr are drained. A run has one terminal reason: `ok`, `error` (non-zero exit or syntax/runtime error), `stopped`, `timeout`, `output_limit`, `start_failed`. Unexpected Android process death must be reported as a worker failure, not green. The UI controller is the only owner of Stop, wall-clock deadline and process death acknowledgement.

Input is UTF-8, explicit newline for `input()`, explicit EOF. Output stdout and stderr separate raw byte streams; per-stream order preserved, no promise of precise cross-stream interleaving. Cap aggregate raw bytes (not Unicode codepoints). A write exceeding cap keeps prefix, triggers terminal output_limit, and controller terminates process. At the exact cap a naturally successful run is still OK. A final incomplete UTF-8 sequence after truncation is displayed with replacement; retain raw byte count. Syntax errors are stderr with terminal error, unless a deliberately tiny cap truncates the traceback (then output_limit). No global interpreter state shared between runs.

## Android service file IPC candidate
The app controller creates a fresh directory `<ANDROID_PRIVATE>/gitdone-worker/<run_id>/` with internal storage only (not exported/user-picked path). UUID recommended; on Android path must be a direct child of the private worker root, and request run_id equals directory name. No other app or network input.
- `request.json` immutable before start: {"run_id":"<id>","source":"print(input())","input_cap":65536,"output_cap":65536}. Source max 16 KiB UTF-8, request max 128 KiB, caps <=1 MiB.
- `stdin.bin` initially empty, controller only appends UTF-8 bytes within cap. The worker consumes lines; after last write and flush, controller creates empty `stdin.eof`. No stdio binary buffer, readline(size), stream replacement, or arbitrary native/OS access guaranteed; this prototype targets print/input/text exercises.
- `stdout.bin`, `stderr.bin`: separately created exclusively by worker; append-only bounded UTF-8 bytes.
- `status.json`: worker writes atomic replacement; run_id plus state running or ok/error/output_limit, exit_code/output_bytes at terminal.
- `output.limit`: empty sentinel set immediately when budget exceeded; controller kills process if it hasn't already exited.
- Controller owns startup and monotonic execution watchdog, records terminal Stop/Timeout/OutputLimit externally if termination required, waits for verified worker death, then drains and only then permits a new run. Stale request ID never accepted. Cleanup only its own completed per-run directory after death; don't delete active run.
- Worker itself has no independent OS timeout/Stop mechanism: a CPU loop requires external lifecycle control. Do not wire this function into Qt GUI thread or Python thread in same process. No claim of protection against malicious Python.

## Host portability and limits

The host subprocess receives a fresh temporary working directory and only the Windows system variables required to launch Python. Python text streams explicitly use UTF-8 and LF on all hosts. Stream byte limits still apply before decoding.
The host prototype controls its direct worker only. Descendant-process termination and inherited-pipe cleanup are unverified. It is not connected to the learning application's runner.
Android lifecycle control, JNI and authoritative process-death acknowledgement remain unverified.

## Android completion acknowledgement

The Android service entry does not raise SystemExit or return into the p4a JNI bootstrap after a terminal result. CPython Py_Exit would call libc exit/atexit in a Java-created thread; a real Android13 trace showed ART mutex destruction/JIT-thread crashes after otherwise correct output.

After closing its streams and atomically writing terminal status, the dedicated Android worker waits. The GUI controller validates the run ID and terminal result while Binder still reports RUNNING, records the expected completion and requests termination through the existing verified Binder endpoint. It waits for death and unbind/release, rechecks the same terminal result, drains output and only then permits restart. Unexpected death is an error even if an apparently successful terminal file already exists. Stop/Timeout/OutputLimit retain precedence and confirmed process-death requirements.

The entry checks its app-private context and exact packageName+:gitdone_worker process name before any Android-only lifecycle action. Host CLI tests retain ordinary process exit; the controller host double explicitly waits after executing the real service logic. An abnormal Android entry exception uses immediate process exit after the dedicated-process guard, bypassing Java VM finalizers; the controller reports unexpected death as an error. This is a lifecycle boundary, not a sandbox against malicious learner code.
