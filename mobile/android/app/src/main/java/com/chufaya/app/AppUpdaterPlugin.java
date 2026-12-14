package com.chufaya.app;

import android.content.Context;
import android.content.Intent;
import android.content.pm.PackageInfo;
import android.net.Uri;
import android.os.Build;
import android.provider.Settings;
import androidx.core.content.FileProvider;
import com.getcapacitor.JSObject;
import com.getcapacitor.Plugin;
import com.getcapacitor.PluginCall;
import com.getcapacitor.PluginMethod;
import com.getcapacitor.annotation.CapacitorPlugin;
import java.io.BufferedInputStream;
import java.io.File;
import java.io.FileInputStream;
import java.io.FileOutputStream;
import java.io.IOException;
import java.io.InputStream;
import java.net.HttpURLConnection;
import java.net.URL;
import java.util.Locale;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;

@CapacitorPlugin(name = "AppUpdater")
public class AppUpdaterPlugin extends Plugin {
    private static final long MIN_APK_BYTES = 100_000L;
    private static final int MAX_REDIRECTS = 5;
    private final ExecutorService executor = Executors.newSingleThreadExecutor();

    @PluginMethod
    @SuppressWarnings("deprecation")
    public void getAppVersion(PluginCall call) {
        try {
            Context ctx = getContext();
            PackageInfo info = ctx.getPackageManager().getPackageInfo(ctx.getPackageName(), 0);
            long versionCode = Build.VERSION.SDK_INT >= Build.VERSION_CODES.P
                ? info.getLongVersionCode()
                : info.versionCode;
            JSObject ret = new JSObject();
            ret.put("versionName", info.versionName != null ? info.versionName : "1.0.0");
            ret.put("versionCode", versionCode);
            ret.put("isNativeAndroid", true);
            call.resolve(ret);
        } catch (Exception e) {
            call.reject("读取应用版本失败: " + e.getMessage());
        }
    }

    @PluginMethod
    public void downloadAndInstall(PluginCall call) {
        String rawPrimary = call.getString("url");
        String rawFallback = call.getString("fallbackUrl");
        String rawFileName = call.getString("fileName");
        Integer rawExpectedSize = call.getInt("expectedSize", 0);
        long expectedSize = rawExpectedSize != null && rawExpectedSize > 0 ? rawExpectedSize.longValue() : 0L;
        String primaryUrl = rawPrimary != null ? rawPrimary.trim() : "";
        String fallbackUrl = rawFallback != null ? rawFallback.trim() : "";

        if (primaryUrl.isEmpty()) {
            call.reject("缺少更新包下载地址");
            return;
        }

        String safeName = (rawFileName != null ? rawFileName : "chufaya-update.apk")
            .replaceAll("[^A-Za-z0-9._-]", "_");
        if (!safeName.toLowerCase(Locale.ROOT).endsWith(".apk")) {
            safeName = safeName + ".apk";
        }

        final String finalFileName = safeName;
        executor.execute(() -> {
            Context ctx = getContext();
            File updatesDir = new File(ctx.getCacheDir(), "updates");
            if (!updatesDir.exists() && !updatesDir.mkdirs()) {
                call.reject("无法创建更新缓存目录");
                return;
            }
            File destFile = new File(updatesDir, finalFileName);
            File partFile = new File(updatesDir, finalFileName + ".part");

            try {
                boolean hasValidCachedApk = expectedSize > 0L
                    && destFile.isFile()
                    && destFile.length() == expectedSize
                    && isValidApkFile(destFile);

                if (hasValidCachedApk) {
                    emitProgress(100, destFile.length(), destFile.length());
                } else {
                    cleanupOldUpdates(updatesDir, finalFileName);
                    try {
                        downloadFile(primaryUrl, partFile);
                    } catch (IOException primaryErr) {
                        if (!fallbackUrl.isEmpty()) {
                            downloadFile(fallbackUrl, partFile);
                        } else {
                            throw primaryErr;
                        }
                    }

                    if (!isValidApkFile(partFile)) {
                        throw new IOException("下载的安装包格式异常，请稍后重试");
                    }

                    if (destFile.exists()) {
                        //noinspection ResultOfMethodCallIgnored
                        destFile.delete();
                    }
                    if (!partFile.renameTo(destFile)) {
                        throw new IOException("写入安装文件失败");
                    }
                }

                if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.O
                    && !ctx.getPackageManager().canRequestPackageInstalls()) {
                    Intent permIntent = new Intent(
                        Settings.ACTION_MANAGE_UNKNOWN_APP_SOURCES,
                        Uri.parse("package:" + ctx.getPackageName())
                    );
                    permIntent.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK);
                    ctx.startActivity(permIntent);

                    JSObject ret = new JSObject();
                    ret.put("installed", false);
                    ret.put("needsPermission", true);
                    ret.put("filePath", destFile.getAbsolutePath());
                    call.resolve(ret);
                    return;
                }

                Uri apkUri = FileProvider.getUriForFile(
                    ctx,
                    ctx.getPackageName() + ".fileprovider",
                    destFile
                );
                Intent intent = new Intent(Intent.ACTION_VIEW);
                intent.setDataAndType(apkUri, "application/vnd.android.package-archive");
                intent.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK | Intent.FLAG_GRANT_READ_URI_PERMISSION);
                ctx.startActivity(intent);

                JSObject ret = new JSObject();
                ret.put("installed", true);
                ret.put("needsPermission", false);
                ret.put("filePath", destFile.getAbsolutePath());
                call.resolve(ret);
            } catch (Exception e) {
                if (partFile.exists()) {
                    //noinspection ResultOfMethodCallIgnored
                    partFile.delete();
                }
                call.reject("下载或安装失败：" + e.getMessage());
            }
        });
    }

    private void cleanupOldUpdates(File updatesDir, String keepFileName) {
        File[] files = updatesDir.listFiles();
        if (files == null) {
            return;
        }
        for (File f : files) {
            if (f.isFile() && !f.getName().equals(keepFileName)) {
                //noinspection ResultOfMethodCallIgnored
                f.delete();
            }
        }
    }

    private boolean isValidApkFile(File file) {
        if (file == null || !file.isFile() || file.length() < MIN_APK_BYTES) {
            return false;
        }
        byte[] header = new byte[4];
        try (FileInputStream fis = new FileInputStream(file)) {
            int n = fis.read(header);
            return n == 4
                && header[0] == 0x50
                && header[1] == 0x4B
                && header[2] == 0x03
                && header[3] == 0x04;
        } catch (IOException e) {
            return false;
        }
    }

    private void downloadFile(String targetUrl, File destFile) throws IOException {
        HttpURLConnection conn = null;
        String currentUrl = targetUrl;

        try {
            for (int hop = 0; hop <= MAX_REDIRECTS; hop++) {
                URL url = new URL(currentUrl);
                conn = (HttpURLConnection) url.openConnection();
                conn.setInstanceFollowRedirects(false);
                conn.setConnectTimeout(15000);
                conn.setReadTimeout(30000);
                conn.setRequestProperty("User-Agent", "ChufayaAndroidUpdater/1.0");
                conn.connect();

                int status = conn.getResponseCode();
                if (status == HttpURLConnection.HTTP_MOVED_TEMP
                    || status == HttpURLConnection.HTTP_MOVED_PERM
                    || status == HttpURLConnection.HTTP_SEE_OTHER
                    || status == 307
                    || status == 308) {
                    String location = conn.getHeaderField("Location");
                    conn.disconnect();
                    if (location == null || location.trim().isEmpty()) {
                        throw new IOException("重定向地址为空");
                    }
                    URL resolved = new URL(url, location);
                    currentUrl = resolved.toString();
                    continue;
                }

                if (status != HttpURLConnection.HTTP_OK) {
                    throw new IOException("HTTP " + status);
                }
                break;
            }

            if (conn == null || conn.getResponseCode() != HttpURLConnection.HTTP_OK) {
                throw new IOException("连接更新服务器超时或重定向次数过多");
            }

            long totalBytes = Build.VERSION.SDK_INT >= Build.VERSION_CODES.N
                ? conn.getContentLengthLong()
                : conn.getContentLength();
            long downloaded = 0L;
            int lastPercent = -1;

            try (
                InputStream in = new BufferedInputStream(conn.getInputStream());
                FileOutputStream out = new FileOutputStream(destFile, false)
            ) {
                byte[] buffer = new byte[8192];
                int read;
                while ((read = in.read(buffer)) != -1) {
                    out.write(buffer, 0, read);
                    downloaded += read;
                    if (totalBytes > 0) {
                        int percent = (int) Math.min(100L, (downloaded * 100L) / totalBytes);
                        if (percent - lastPercent >= 2 || percent == 100) {
                            lastPercent = percent;
                            emitProgress(percent, downloaded, totalBytes);
                        }
                    } else if (downloaded % (131072) < 8192) {
                        emitProgress(0, downloaded, -1L);
                    }
                }
                out.flush();
            }

            if (destFile.length() < MIN_APK_BYTES) {
                throw new IOException("安装包校验异常（文件体积过小）");
            }
            emitProgress(100, destFile.length(), destFile.length());
        } finally {
            if (conn != null) {
                conn.disconnect();
            }
        }
    }

    private void emitProgress(int percent, long downloadedBytes, long totalBytes) {
        JSObject payload = new JSObject();
        payload.put("percent", percent);
        payload.put("downloadedBytes", downloadedBytes);
        payload.put("totalBytes", totalBytes);
        notifyListeners("downloadProgress", payload);
    }
}
