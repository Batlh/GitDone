# GitDone | Android Worker Prototype (review-only)

**Status:** executable host reference and p4a service-entry prototype. No Android device/emulator runtime or native GUI controller verification. The process boundary is **lifecycle separation only**, not a security sandbox. This is for trusted, learner-authored local snippets. Do not use untrusted downloads, other users' code, native libraries, external processes, network, or filesystem tasks with this prototype. The learning application has an explicit ServiceRequest integration candidate. Its native Java/JNI backend still needs compilation and Android lifecycle qualification.

## Run the actual entry points
From the extracted `android-worker/` directory (Python 3.12+):
```sh
python -m unittest discover -s tests -v
python -m android_worker lesson.py --input $'230\n' --timeout 5 --output-cap 65536
```
`lesson.py` should be a trusted exercise, e.g. `print("Spannung:", input(), "V")`. The second command uses the host supervisor with a fresh subprocess per exercise; it is explicitly unavailable on Android. On Windows PowerShell use `--input "230`n"` or a Python host API call. Tests are standard-library only.

## Scope
- `android_worker/runtime.py`: portable trusted-code worker entry, executed ONLY inside the disposable process.
- `android_worker/host.py`: executable reference for UX/state/output semantics, not an Android adapter, not a sandbox.
- `android_worker/service.py`, `service_entry.py`: proposed Python-for-Android service entry and per-run file IPC; actual service entry exercised on Linux; requires a native Android lifecycle controller.
- `tests/`: host reference contract and service entry tests. They run actual worker processes using benign examples. The GitHub Actions desktop matrix runs these tests.
- `CONTRACT.md`: normative prototype interface and acceptance gates.
- `ANDROID_INTEGRATION.md`: primary-source evidence from pinned Qt/p4a, open integration questions, and device checklist.

The APK build exercises the separate Qt GUI feasibility spike. Worker lifecycle qualification and target-device tests are separate steps. The application integration candidate is described in ../docs/android-app-integration.md. The existing Qt spike does not include that complete integration.
