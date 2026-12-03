# Android integration review | Qt 6.12.1 / p4a 58d21141

## Verified primary-source facts
Pinned upstream p4a stable v2026.05.09, commit 58d21141f17c889bf8585f5665921d72028f8831:
- [Qt Android manifest template](https://github.com/kivy/python-for-android/blob/58d21141f17c889bf8585f5665921d72028f8831/pythonforandroid/bootstraps/qt/build/templates/AndroidManifest.tmpl.xml) generates per-service `:service_<name>` processes.
- [Generated service template](https://github.com/kivy/python-for-android/blob/58d21141f17c889bf8585f5665921d72028f8831/pythonforandroid/bootstraps/common/build/templates/Service.tmpl.java) populates private app paths and service entrypoint, start/stop helpers.
- [PythonService.java](https://github.com/kivy/python-for-android/blob/58d21141f17c889bf8585f5665921d72028f8831/pythonforandroid/bootstraps/common/build/src/main/java/org/kivy/android/PythonService.java) loads Python native libraries, invokes native entry in a service thread, stops self when it returns, kills service process in onDestroy. This is separate process lifecycle, not security sandbox; same UID service can access app-private paths.
- [native bootstrap](https://github.com/kivy/python-for-android/blob/58d21141f17c889bf8585f5665921d72028f8831/pythonforandroid/bootstraps/common/build/jni/application/src/start.c) exports ANDROID_PRIVATE and PYTHON_SERVICE_ARGUMENT.
- [Android manifest service documentation](https://developer.android.com/guide/topics/manifest/service-element) explains exported/process/isolatedProcess. True isolatedProcess is a different UID and may not access same app private files; the upstream p4a loader expects filesDir/app, so do not blindly enable it. This prototype does NOT claim Android isolated UID or security sandbox.

## Integration candidate
1. Keep Qt GUI and worker process separate. Include package directory and service_entry.py with standard p4a Qt app sources; Buildozer [app] candidate `services = gitdoneworker:service_entry.py` (non-sticky, no foreground service unless future permission/review). Verify actual APK manifest, generated service class, private payload and native ELF; assert no INTERNET or unnecessary storage permissions, service non-exported and separate process, allowBackup false.
2. Android Qt GUI needs a small native bridge to explicitly start the named service with private run path and to stop it. The p4a generated Java API has start(Context,String) and stop(Context), but its service is not a bound service controller. **Actual Android Qt service bootstrap library loading, JNI invocation, and authoritative process-death acknowledgement are still unverified.** Do not treat stopService return as proof of death. The integration must prototype native lifecycle bridge and death acknowledgement (e.g. an explicit bindable lifecycle endpoint with Android Binder death notification), then run device tests; no sticky auto-restart. Do not add Pyjnius or other dependency without compatibility/license review.
3. The host controller test covers stop and timeout through child process termination. On Android, use verified lifecycle termination; never use host subprocess path, never run interpreter snippets in Qt GUI, and never call a thread-only stop a success.
4. Android SDK API35/ARM64 cloud build previously verified the Qt UI feasibility APK only. This worker package is separate, no worker Android APK installed. Cloud `/dev/kvm` absent; no connected Android device. A host test of Android service entry is not Android execution.

## Device acceptance, required per Android version / ABI
- install test-only APK and check service process PID distinct from GUI, non-exported and permission-free manifest; GUI remains responsive during trusted loop.
- input prompt UTF-8, user sends line after prompt, separated stdout/stderr, Unicode output; syntax-error stderr and clean terminal error.
- stop trusted CPU loop, verify worker death and unchanged GUI, successful fresh run afterwards (new run ID/process).
- timeout while waiting for input; verify worker death, successful fresh run.
- combined output cap exceeded, verify at most cap raw bytes and worker death, fresh run succeeds.
- close activity/background then reopen; no orphan/sticky process, no source/output cross-run leakage.
- repeat in airplane mode and target 16KiB page device/emulator. Actual logs required. Do not promote until all pass.

All source observations checked 03.12.2026. No GitHub branch changes, pushes or releases. Integration and signing are handled separately.
