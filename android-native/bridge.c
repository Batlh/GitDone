/* Fixed JNI ABI for the bundled Android worker. No Qt headers or Pyjnius needed. */
#include <jni.h>
#include <stdio.h>
#include <stdlib.h>

#define PUBLIC __attribute__((visibility("default")))
static JavaVM *vm;
static jclass bridge;
static jmethodID start_id, stop_id, state_id, release_id;
static int configured;

JNIEXPORT jint JNICALL JNI_OnLoad(JavaVM *value, void *reserved) {
    (void)reserved;
    JNIEnv *env = NULL;
    if ((*value)->GetEnv(value, (void *)&env, JNI_VERSION_1_6) != JNI_OK) return JNI_ERR;
    jclass local = (*env)->FindClass(env, "io/github/batlh/gitdone/WorkerBridge");
    if (!local) return JNI_ERR;
    bridge = (*env)->NewGlobalRef(env, local);
    (*env)->DeleteLocalRef(env, local);
    if (!bridge) return JNI_ERR;
    start_id = (*env)->GetStaticMethodID(env, bridge, "start", "(Ljava/lang/String;)I");
    stop_id = (*env)->GetStaticMethodID(env, bridge, "stop", "()I");
    state_id = (*env)->GetStaticMethodID(env, bridge, "state", "()I");
    release_id = (*env)->GetStaticMethodID(env, bridge, "release", "()I");
    if ((*env)->ExceptionCheck(env) || !start_id || !stop_id || !state_id || !release_id) return JNI_ERR;
    vm = value;
    return JNI_VERSION_1_6;
}
JNIEXPORT void JNICALL Java_io_github_batlh_gitdone_WorkerBridge_nativeInitialize(
        JNIEnv *env, jclass type, jstring native_directory, jstring private_directory) {
    (void)type;
    const char *native = (*env)->GetStringUTFChars(env, native_directory, NULL);
    if (!native) return;
    const char *private = (*env)->GetStringUTFChars(env, private_directory, NULL);
    if (!private) { (*env)->ReleaseStringUTFChars(env, native_directory, native); return; }
    char path[4096];
    int length = snprintf(path, sizeof(path), "%s/libgitdonebridge.so", native);
    if (native[0] == '/' && private[0] == '/' && length > 0 && (size_t)length < sizeof(path)
            && setenv("GITDONE_BRIDGE_LIBRARY", path, 1) == 0
            && setenv("GITDONE_ANDROID_PRIVATE", private, 1) == 0) configured = 1;
    (*env)->ReleaseStringUTFChars(env, native_directory, native);
    (*env)->ReleaseStringUTFChars(env, private_directory, private);
}
PUBLIC int gitdone_worker_api_version(void) { return configured && vm ? 1 : 0; }
static int call(jmethodID method, const char *argument) {
    if (!configured || !vm) return -1;
    JNIEnv *env = NULL;
    int attached = 0;
    jint result = (*vm)->GetEnv(vm, (void *)&env, JNI_VERSION_1_6);
    if (result == JNI_EDETACHED) {
        if ((*vm)->AttachCurrentThread(vm, (void *)&env, NULL) != JNI_OK) return -1;
        attached = 1;
    } else if (result != JNI_OK) return -1;
    jstring text = argument ? (*env)->NewStringUTF(env, argument) : NULL;
    int value = -1;
    if (!argument || text) value = argument
        ? (*env)->CallStaticIntMethod(env, bridge, method, text)
        : (*env)->CallStaticIntMethod(env, bridge, method);
    if ((*env)->ExceptionCheck(env)) { (*env)->ExceptionClear(env); value = -1; }
    if (text) (*env)->DeleteLocalRef(env, text);
    if (attached) (*vm)->DetachCurrentThread(vm);
    return value;
}
PUBLIC int gitdone_worker_start(const char *directory) { return directory ? call(start_id, directory) : -1; }
PUBLIC int gitdone_worker_state(void) { return call(state_id, NULL); }
PUBLIC int gitdone_worker_stop(void) { return call(stop_id, NULL); }
PUBLIC int gitdone_worker_release(void) { return call(release_id, NULL); }
