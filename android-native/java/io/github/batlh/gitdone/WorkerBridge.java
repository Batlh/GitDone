package io.github.batlh.gitdone;

import android.content.ComponentName;
import android.content.Context;
import android.content.Intent;
import android.content.ServiceConnection;
import android.os.Handler;
import android.os.IBinder;
import android.os.Looper;
import android.os.Parcel;
import android.os.Process;
import android.os.RemoteException;
import java.io.File;
import java.io.IOException;

/** One worker owner. Only Binder death changes a bound worker to DEAD. */
public final class WorkerBridge {
    // ABI v1 states: IDLE=0, BINDING=1, RUNNING=2, DEAD=3, BLOCKED=4, STOPPING=5.
    private static Context context;
    private static final Handler main = new Handler(Looper.getMainLooper());
    private static int state = 0;
    private static boolean stopRequested;
    private static boolean workerVerified;
    private static String directory;
    private static IBinder endpoint;
    private static ServiceConnection connection;
    private static native void nativeInitialize(String nativeDirectory, String filesDirectory);
    private WorkerBridge() {}
    static synchronized void initialize(Context app) {
        context = app.getApplicationContext();
        nativeInitialize(context.getApplicationInfo().nativeLibraryDir, context.getFilesDir().getAbsolutePath());
    }
    public static synchronized int state() { return state; }
    public static synchronized int start(String value) {
        if (context == null || state != 0) return -1;
        try {
            File run = new File(value).getCanonicalFile();
            File root = new File(context.getFilesDir(), "gitdone-worker").getCanonicalFile();
            if (!root.equals(run.getParentFile()) || !run.getName().matches("[0-9a-f]{32}")
                    || !new File(run, "request.json").isFile()) return -1;
            directory = run.getAbsolutePath();
        } catch (IOException e) { return -1; }
        state = 1;
        stopRequested = false;
        workerVerified = false;
        main.post(WorkerBridge::bind);
        return 0;
    }
    private static synchronized void bind() {
        connection = new ServiceConnection() {
            public void onServiceConnected(ComponentName name, IBinder remote) { connected(this, remote); }
            public void onServiceDisconnected(ComponentName name) {
                // Await DeathRecipient; a lost connection alone is not a death acknowledgement.
            }
            public void onNullBinding(ComponentName name) { blocked(this); }
            public void onBindingDied(ComponentName name) { blocked(this); }
        };
        try {
            if (!context.bindService(new Intent(context, LearnerService.class), connection, Context.BIND_AUTO_CREATE))
                blocked();
        } catch (RuntimeException e) { blocked(); }
    }
    private static synchronized void connected(ServiceConnection expected, IBinder remote) {
        if (connection != expected || state == 3) return;
        endpoint = remote;
        try {
            remote.linkToDeath(() -> died(remote), 0);
            Parcel input = Parcel.obtain(), output = Parcel.obtain();
            try {
                input.writeInterfaceToken(LearnerService.DESCRIPTOR);
                if (!remote.transact(LearnerService.GET_PID, input, output, 0)) throw new RemoteException();
                output.readException();
                int pid = output.readInt();
                if (pid <= 0 || pid == Process.myPid()) throw new SecurityException("Worker shares GUI process");
                workerVerified = true;
            } finally { input.recycle(); output.recycle(); }
            if (stopRequested) terminate();
            else {
                context.startService(LearnerService.request(context, directory));
                state = 2;
            }
        } catch (RemoteException | RuntimeException e) {
            stopRequested = true;
            terminate();
        }
    }
    public static synchronized int stop() {
        if (state == 0 || state == 3) return 0;
        stopRequested = true;
        main.post(WorkerBridge::terminate);
        return 0;
    }
    private static synchronized void terminate() {
        if (state == 0 || state == 3) return;
        if (endpoint == null) return; // If binding times out, remain blocked; never claim it died.
        if (!workerVerified) {
            state = 4;
            if (connection != null) {
                try { context.unbindService(connection); }
                catch (IllegalArgumentException ignored) {}
                connection = null;
            }
            return;
        }
        state = 5;
        Parcel data = Parcel.obtain();
        try {
            data.writeInterfaceToken(LearnerService.DESCRIPTOR);
            endpoint.transact(LearnerService.TERMINATE, data, null, IBinder.FLAG_ONEWAY);
        } catch (RemoteException e) {
            // DeathRecipient owns the authoritative transition.
        } finally { data.recycle(); }
    }
    private static synchronized void blocked(ServiceConnection expected) {
        if (connection == expected) blocked();
    }
    private static synchronized void blocked() {
        if (state != 3) state = 4;
        stopRequested = true;
        if (endpoint != null) terminate();
    }
    private static synchronized void died(IBinder remote) {
        if (endpoint != remote) return;
        state = 3;
        main.post(() -> {
            synchronized (WorkerBridge.class) {
                if (connection != null) {
                    try { context.unbindService(connection); }
                    catch (IllegalArgumentException ignored) {}
                    connection = null;
                }
            }
        });
    }
    public static synchronized int release() {
        if (state != 3 || connection != null) return -1;
        endpoint = null;
        directory = null;
        state = 0;
        return 0;
    }
}
