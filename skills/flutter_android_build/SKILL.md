---
name: flutter_android_build
description: Step-by-step Flutter & Android APK build playbook (handles non-ASCII paths, Gradle VFS/Kotlin incremental errors, ANDROID_HOME, and INTERNET permission)
enabled: true
---

# Skill: Flutter & Android APK Build Playbook

Follow these exact engineering steps whenever building a Flutter Android APK on Linux, macOS, or Windows:

1. **Check Toolchain & Environment First**:
   - Ensure `flutter`, `java`, `ANDROID_HOME` (`$HOME/Android/Sdk`), `cmdline-tools/latest/bin`, and `platform-tools` are in `PATH`.
   - Never run `flutter build apk` blindly in a loop if it fails with the same error twice.

2. **Non-ASCII Path Guard (CRITICAL on Linux/localized desktop folders)**:
   - Gradle VFS, Kotlin incremental compiler, and AAPT2 frequently fail with `Changes are not tracked, unable determine incremental changes.` when the project path contains non-ASCII characters (e.g., localized folder names) or spaces.
   - Fix: Copy `lib/` and `pubspec.yaml` (plus `assets/` if present) to a pure ASCII temp directory like `/tmp/prisma_mobile_build` and build there, then copy the resulting `app-release.apk` back to the target folder.

3. **Clean Android Template & Release Permissions**:
   - Run `flutter create --platforms=android --project-name prisma_mobile .` inside the ASCII build directory so `android/` matches the installed Flutter/AGP/Kotlin version.
   - Ensure `<uses-permission android:name="android.permission.INTERNET"/>` exists inside `android/app/src/main/AndroidManifest.xml` (required for `--release` APKs to make HTTP/SSE/WebSocket calls).
   - Append `kotlin.incremental=false` and `org.gradle.vfs.watch=false` to `android/gradle.properties` to prevent Gradle VFS/incremental crash loops.

4. **Build & Verify**:
   - Run `flutter pub get && flutter build apk --release`.
   - For long builds under shell timeouts, run in background with `nohup ... > /tmp/flutter_apk_build.log 2>&1 &` and inspect the log once finished — if the log shows `BUILD FAILED`, STOP retrying the same command and diagnose the exact root cause immediately.
