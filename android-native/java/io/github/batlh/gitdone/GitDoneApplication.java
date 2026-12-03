package io.github.batlh.gitdone;

import android.app.Activity;
import android.app.Application;
import android.os.Bundle;
import org.qtproject.qt.android.bindings.QtApplication;

/** Initializes the fixed native bridge; never loads code selected by course data. */
public final class GitDoneApplication extends QtApplication {
    @Override public void onCreate() {
        super.onCreate();
        System.loadLibrary("gitdonebridge");
        WorkerBridge.initialize(this);
        registerActivityLifecycleCallbacks(new Application.ActivityLifecycleCallbacks() {
            public void onActivityCreated(Activity a, Bundle b) {}
            public void onActivityStarted(Activity a) {}
            public void onActivityResumed(Activity a) {}
            public void onActivityPaused(Activity a) { WorkerBridge.stop(); }
            public void onActivityStopped(Activity a) { WorkerBridge.stop(); }
            public void onActivitySaveInstanceState(Activity a, Bundle b) {}
            public void onActivityDestroyed(Activity a) { WorkerBridge.stop(); }
        });
    }
}
