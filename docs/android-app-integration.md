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

## Integrated CI build

The Android integrated QA workflow builds the real app from a fresh Ubuntu runner. It uses the existing pinned Qt/p4a SDK setup in integrated mode, CPython 3.14.10 and the same-version Qt/Shiboken 6.12.1 wheels. The separate spike jobs remain available.
The local gitdone_coredeps recipe builds rpds-py 2026.9.1 from its SHA-256-pinned official source with Rust 1.100.1, Maturin 1.16.0 and the actual target CPython. Cargo --locked retains crate checksums. Pure Python dependencies come from exact SHA-256-pinned official wheels. Host wheels cannot satisfy the Android native requirement.
The staged app and Java/C inputs come from exact Git blobs with automatic newline conversion disabled. Personal profiles and untracked source never enter staging. The manifest binds every packaged application file to its source hash. The build separately records dependency-member and Rust-license-member hashes.
The Qt service loader patch applies only to the pinned p4a tree after the existing Python overlay. It selects the application/service manifest and loads main_arm64-v8a, the actual Qt library which exports PythonService.nativeStart. No libmain.so alias is added.
The workflow compiles the JNI library from staged C, builds Java/DEX and validates actual APK manifest, permissions, native ABI/alignment, JNI symbols, loader DEX, source payload, target dependencies and licenses before uploading a debug artifact plus checksums/reports. No release or production key is used. Static CI acceptance does not verify Android launch, ART/Binder lifecycle or lesson grading on a device.

Buildozer 1.6.0 injects sitecustomize.py into the temporary build payload. Its official source-package SHA-256 and exact helper hash are recorded in THIRD_PARTY_NOTICES.md together with the upstream license. The verifier accepts this fixed helper in addition to the staged tracked files and p4a metadata; arbitrary additional files still fail.

The full p4a orchestration compiles site-package bytecode and normally excludes Python source. The app core recipe explicitly retains the original .py files for introspection and per-wheel source hashes. The pinned p4a bundle step renames the rpds target extension to rpds/rpds.so; the dependency manifest records that single path mapping while preserving the original member content hash and verifying the Android ELF before staging. Host native wheels remain rejected.

Some pinned official wheels also contain files in tests directories. The core recipe retains those audited members as well, so dependency/license verification covers the complete original wheel inventory rather than an implicit p4a-filtered subset. Generated __pycache__ directories remain excluded.

## Shared C++ runtime contract

The published Shiboken 6.12.1 ARM64 wheel contains an NDK-r30 build which imports std::__ndk1::__hash_memory. The older shared C++ runtime previously selected by the build lacks that symbol and caused a real Android 13 startup failure before Python started.
The QA package now supplies the Android ARM64 libc++_shared.so from official NDK 30.0.16248370, with pinned archive and member SHA-256. The fixed Windows host archive is only a source container for this Android target library; no Windows executables are used on the Linux runner. CPython/JNI compilation retains the qualified NDK-r28c/API28 configuration. Runtime selection is explicit and independently checked against all packaged strong C++ namespace imports.
The exact NDK NOTICE, source properties and provenance are included as generated payload files with hashes. The APK verifier rejects the original missing-symbol runtime and verifies the final packaged runtime hash after Buildozer copying. This complements ELF alignment and ABI checks.
A separate local diagnostic package using the unchanged app payload and corrected runtime opened the real learning UI and successfully graded a bundled example on an authorized ARM64 Android 13 device. The device uses 4-KiB pages. This observation does not substitute for testing the newly rebuilt CI APK, offline mode, lifecycle cases or a 16-KiB device. Device logs and diagnostic signing material remain private.

## Dedicated-process completion

A real Android13 Slim QA test exposed native worker exit faults: SystemExit in the service entry called Py_Exit/libc exit from a JNI thread and raced ART/JIT destructor activity. Correct lesson output alone is insufficient lifecycle evidence.

The service now holds the dedicated process alive after its atomic terminal status. The controller authorizes normal completion by requesting termination through Binder while it is still RUNNING, and accepts a result only after death acknowledgement, unbind/release and an unchanged terminal status. Unrequested death fails even when a terminal file exists. Startup/Stop/Timeout/OutputLimit and uncertain-death blocking remain unchanged. The service refuses Android-only handling in the GUI or another app process. Host tests use an explicit held-process double and do not establish device behavior. A separately built diagnostic APK and a fresh CI APK must be distinguished in test reports.
