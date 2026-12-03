package io.github.batlh.gitdone;

import android.app.Application;
import android.content.Context;
import android.content.Intent;
import android.os.Binder;
import android.os.IBinder;
import android.os.Parcel;
import android.os.Process;
import android.os.RemoteException;
import org.kivy.android.PythonService;

/** A disposable same-UID process. This service is not a security sandbox. */
public final class LearnerService extends PythonService {
    static final String DESCRIPTOR = "io.github.batlh.gitdone.worker.v1";
    static final int GET_PID = IBinder.FIRST_CALL_TRANSACTION;
    static final int TERMINATE = IBinder.FIRST_CALL_TRANSACTION + 1;
    private final Binder endpoint = new Binder() {
        @Override protected boolean onTransact(int code, Parcel data, Parcel reply, int flags)
                throws RemoteException {
            if (Binder.getCallingUid() != Process.myUid()) throw new SecurityException("Wrong UID");
            data.enforceInterface(DESCRIPTOR);
            if (code == GET_PID && reply != null) {
                reply.writeNoException();
                reply.writeInt(Process.myPid());
                return true;
            }
            if (code == TERMINATE && separateProcess()) {
                Process.killProcess(Process.myPid());
                return true;
            }
            return super.onTransact(code, data, reply, flags);
        }
    };
    private boolean separateProcess() {
        return (getPackageName() + ":gitdone_worker").equals(Application.getProcessName());
    }
    @Override public IBinder onBind(Intent intent) { return separateProcess() ? endpoint : null; }
    @Override public int onStartCommand(Intent intent, int flags, int startId) {
        return separateProcess() ? super.onStartCommand(intent, flags, startId) : START_NOT_STICKY;
    }
    @Override public void onDestroy() { if (separateProcess()) super.onDestroy(); }
    @Override public int startType() { return START_NOT_STICKY; }
    @Override public void onTaskRemoved(Intent intent) {
        if (separateProcess()) Process.killProcess(Process.myPid());
    }
    @Override public void run() {
        if (!separateProcess()) return;
        try { super.run(); }
        finally { Process.killProcess(Process.myPid()); }
    }
    static Intent request(Context context, String directory) {
        String files = context.getFilesDir().getAbsolutePath();
        String app = files + "/app";
        Intent intent = new Intent(context, LearnerService.class);
        intent.putExtra("androidPrivate", files);
        intent.putExtra("androidArgument", app);
        intent.putExtra("serviceEntrypoint", "service_entry.py");
        intent.putExtra("pythonName", "gitdoneworker");
        intent.putExtra("pythonHome", app);
        intent.putExtra("pythonPath", app + ":" + app + "/lib");
        intent.putExtra("pythonServiceArgument", directory);
        intent.putExtra("serviceStartAsForeground", "false");
        intent.putExtra("serviceTitle", "GitDone");
        intent.putExtra("smallIconName", "");
        intent.putExtra("contentTitle", "");
        intent.putExtra("contentText", "");
        return intent;
    }
}
