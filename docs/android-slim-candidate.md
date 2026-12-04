# Android Widgets subset candidate

The full integrated QA package remains the working baseline. A separately built slim QA candidate uses package io.github.batlh.gitdoneslimqa and artifact GitDone-Slim-QA-arm64-v8a-debug.apk. Neither workflow publishes a release or uses production signing keys. The candidate must not replace the baseline until actual device tests pass.

## Build contract

The shared build entry is unchanged by default. GITDONE_SLIM_QT=1 is accepted only with GITDONE_INTEGRATED_APP=1. The Android slim candidate QA workflow supplies both flags on a fresh Ubuntu runner. The existing integrated and spike workflows retain their default packaging paths. Common toolchain, CPython, rpds, JNI/service, runtime-symbol, permission, alignment and license gates remain in force.

The subset helper verifies both original official Qt/Shiboken wheel hashes. It audits staged application imports against Core, Gui and Widgets, gathers Android dependency XML plugin paths, and computes a complete DT_NEEDED closure without executing target libraries. Unknown dependencies fail the build. New direct Qt imports require reviewing the policy.

Excluded optional plugins are the desktop/headless minimal and offscreen platforms, PDF image rendering and Qt VirtualKeyboard. Android native input remains the intended keyboard backend and needs device verification. SVG/icon and other bundled image-format support remains. A QML/Quick dependency fails this candidate rather than silently dropping required resources.

The generated upstream Qt recipe is retained with its copyright/license header. A build-only subclass prunes exactly hashed, wheel-owned members after the normal upstream installation. It preserves required binaries, Python support files, wheel metadata, license evidence and Qt base translations. Unused native modules, QML resources and translations of unused Qt modules are excluded. Existing source/dependency/license payload validation is preserved. Final APK acceptance additionally verifies every retained Qt member and native-library hash, rejects every excluded member and checks the full selected native inventory.

This first candidate intentionally preserves the original two-location native layout for selected modules. Native deduplication is a separate later experiment so loader-path changes do not obscure module-pruning regressions. Original wheels are never modified; the exact retained/removed member manifest is uploaded as apk-slim-qt-plan.json.

## Size and device qualification

apk-size-review.json records actual APK bytes, native compressed/uncompressed bytes and nested Python/private archive regular-file sizes. Its installed-content sum counts the APK, extracted native files, the extracted compressed libpybundle.so archive and its unpacked regular files separately. The manifest requires extractNativeLibs=true. The sum excludes filesystem allocation, ART/dex optimization, caches and additional runtime copies. It is not Android Settings storage accounting. Compare only like-for-like metrics; device screenshots and raw measurements remain private.

Local real-wheel validation confirms an approximately192-MB reduction in installed PySide wheel contents before any native deduplication. This does not establish final APK savings or a working device result. A fresh CI APK must pass independent checksum/payload checks, then cold start, actual offline course/example grading, stop, timeout, restart, native keyboard/UTF-8, icons/themes/fonts, course/assessment navigation and progress persistence. Background/close lifecycle and16-KiB hardware remain separate gates. Do not mark the candidate device-qualified from host/static tests.

No ordinary Android process is a security sandbox; the worker retains the app UID's access. Course validation, trusted bundled adapters and separate worker lifecycle controls remain unchanged.
