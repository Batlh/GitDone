# Android learning app integration candidate

## Entry and payload

Application entry is main.py at the staged app root. It calls learning_studio.app.main and opens the complete LearningWindow. studio.py remains a desktop compatibility entry and contains the shared exercise UI.
Required staged paths are main.py, studio.py, learning_studio/**, courses/**, design/course-schema-v2.json, assets/**, LICENSE, NOTICE and THIRD_PARTY_NOTICES.md. Copy android-worker/android_worker/** to android_worker/** and android-worker/service_entry.py to service_entry.py at the staged root.
Include py, json, png, ico, svg, txt and md payload extensions explicitly. XML adaptive icons are Android resources, outside the private Python payload. Personal SQLite profiles and local exercises must never enter staging.

## Python dependencies

Use the existing pinned requirements.txt versions. PySide6-Essentials/Shiboken host packages correspond to the existing matching Android Qt wheels. Core requires jsonschema 4.26.0, attrs 26.1.0, jsonschema-specifications 2025.9.1, referencing 0.37.0, rpds-py 2026.9.1 and typing-extensions 4.16.0. rpds requires a matching Android native extension. Preserve schema validation. No Pyjnius or extra Python packages are planned for the native controller; ctypes and file IPC are standard-library components.

## Native bridge paths and packaging contract

Native source will live in android-native/bridge.c and Java under android-native/java/io/github/batlh/gitdone/. The application subclass is io.github.batlh.gitdone.GitDoneApplication, extending QtApplication. The service is io.github.batlh.gitdone.LearnerService, extending the pinned p4a PythonService.
Compile bridge.c with the qualified NDK into libgitdonebridge.so for arm64-v8a with 16 KiB ELF alignment. Include it in APK native libraries. The application loads it before Python startup. No JNI code from course files is accepted.
The manifest must select GitDoneApplication and declare LearnerService with android:process=":gitdone_worker", android:exported="false", android:stopWithTask="true". Keep backup disabled and no INTERNET/storage/foreground-service permissions. The bridge requires extracted native libraries accessible via applicationInfo.nativeLibraryDir. Keep the Qt activity entry unchanged.
The service entrypoint is service_entry.py. Python home and path follow the pinned p4a template, with filesDir/app and filesDir/app/lib. ANDROID_PRIVATE is filesDir. A single immutable request lives in filesDir/gitdone-worker/<uuid>/ with the existing android-worker/CONTRACT.md file IPC.
The controller must link Binder death before starting Python, retain a busy state through stop, drain output only after death, and permit restart only after death acknowledgement. An uncertain native lifecycle leaves execution unavailable. Code remains trusted learner code with app UID access, not an OS security sandbox.

## Qualification

These are integration candidates until the cloud packaging build and Android device lifecycle tests pass. Host fakes exercise protocol/state logic only. They do not verify JNI, ART loading, Android process death or the actual on-device Qt frontend. Packaging/toolchain changes remain owned by the cloud build qualification work; this change does not edit the existing spike build script.

Native C ABI v1 exports gitdone_worker_api_version, start(directory), state, stop and release. State IDs are IDLE 0, BINDING 1, RUNNING 2, DEAD 3, BLOCKED 4 and STOPPING 5. release returns 0 only after Binder death and unbind. Application startup exports GITDONE_BRIDGE_LIBRARY and GITDONE_ANDROID_PRIVATE into the native environment before Python starts. The Python loader accepts only the fixed library basename and ABI. The service additionally refuses execution and process termination if Android reports a process name other than packageName + :gitdone_worker.

Example native compile, using the qualified cloud NDK toolchain and its API-28 aarch64 clang: -shared -fPIC -fvisibility=hidden -O2 -Wl,-z,max-page-size=16384 -Wl,-z,common-page-size=16384 android-native/bridge.c -o libgitdonebridge.so. Java sources must be compiled together with the actual QtApplication and pinned p4a PythonService classes. Local host tests use an explicit subprocess test double; that double is never a production Android backend.
