package com.trombadario.update

import android.app.PendingIntent
import android.content.Context
import android.content.Intent
import android.content.pm.PackageInstaller
import android.os.Build
import android.util.Log
import androidx.core.content.pm.PackageInfoCompat
import com.trombadario.BuildConfig
import com.trombadario.R
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.SupervisorJob
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.launch
import kotlinx.coroutines.withContext
import okhttp3.OkHttpClient
import okhttp3.Request
import java.io.File
import java.util.concurrent.TimeUnit

sealed class AppUpdateState {
    data object Idle : AppUpdateState()
    data object Checking : AppUpdateState()
    data object UpToDate : AppUpdateState()

    /** Local build ("0.0.0-dev"): not a release, so there's nothing to compare against. */
    data object DevBuild : AppUpdateState()
    data class Downloading(val version: String, val progress: Float) : AppUpdateState()
    data class Ready(val version: String, val apk: File) : AppUpdateState()
    data class Installing(val version: String, val apk: File) : AppUpdateState()
    data class Failed(val message: String) : AppUpdateState()
}

/**
 * Self-update from the project's GitHub Releases - the app is side-loaded, there's no
 * store doing this for it. Every time the app comes to the foreground it checks the latest
 * release and, when it's newer, downloads the APK in the background; installing is one tap
 * (banner on Hoje and Anotações, or Configurações), because installing an update kills the
 * running app and doing that on its own would close it mid-use.
 *
 * This is the only request the app makes outside the home network, and it carries no
 * data of ours: it asks GitHub which version is out and downloads a public APK. It does
 * not go through the home-network gate on purpose - the gate guards the family's data,
 * and an update is useful precisely when the phone is anywhere.
 *
 * The install goes through PackageInstaller, the platform's session API. With
 * UPDATE_PACKAGES_WITHOUT_USER_ACTION (Android 12+) a self-update needs no system
 * confirmation once the user has allowed Trombadário to install apps; otherwise the
 * system shows its own dialog. Android itself refuses an APK not signed with the same
 * key, so a debug build can never be "updated" into the release one.
 */
object AppUpdateCoordinator {

    private const val TAG = "AppUpdateCoordinator"
    private const val UPDATES_DIR = "updates"
    private const val RECHECK_MS = 60 * 60 * 1000L
    const val ACTION_INSTALL_STATUS = "com.trombadario.action.UPDATE_INSTALL_STATUS"

    private val scope = CoroutineScope(SupervisorJob() + Dispatchers.IO)

    // Its own client, not the API one: that one carries the session token and points at
    // the home server, neither of which has any business going to GitHub.
    private val http = OkHttpClient.Builder()
        .connectTimeout(15, TimeUnit.SECONDS)
        .readTimeout(30, TimeUnit.SECONDS)
        .build()

    // The check reads the redirect itself, so this one must not follow it.
    private val noRedirects = http.newBuilder().followRedirects(false).build()

    private val _state = MutableStateFlow<AppUpdateState>(AppUpdateState.Idle)
    val state: StateFlow<AppUpdateState> = _state.asStateFlow()

    /** Quando a última procura terminou dizendo "está em dia". */
    @Volatile private var lastUpToDateAt = 0L

    private val installedVersion: SemVer? = SemVer.parse(BuildConfig.VERSION_NAME)

    /**
     * Toda vez que o app vem pra frente, não só no cold start. O processo é
     * acordado em segundo plano pelo WorkManager a cada 15 min, então "cold
     * start" quase nunca é a pessoa abrindo o app - a procura feita ali podia
     * ter horas, ou ter falhado sem rede e nunca mais ser refeita.
     *
     * Já em dia, espera [RECHECK_MS] antes de perguntar de novo: abrir o app dez
     * vezes seguidas não precisa de dez idas ao GitHub. Falhou ou nunca procurou,
     * procura já.
     */
    fun checkOnForeground(context: Context) {
        if (_state.value is AppUpdateState.UpToDate &&
            System.currentTimeMillis() - lastUpToDateAt < RECHECK_MS
        ) {
            return
        }
        check(context.applicationContext, silent = true)
    }

    /** Manual "procurar atualização" from Configurações. */
    fun checkNow(context: Context) {
        check(context.applicationContext, silent = false)
    }

    private fun check(context: Context, silent: Boolean) {
        val current = installedVersion
        if (current == null) {
            _state.value = AppUpdateState.DevBuild
            return
        }
        when (_state.value) {
            is AppUpdateState.Checking, is AppUpdateState.Downloading,
            is AppUpdateState.Ready, is AppUpdateState.Installing -> return
            else -> {}
        }
        _state.value = AppUpdateState.Checking
        scope.launch {
            val release = try {
                ReleaseParser.newerThan(current, ReleaseParser.fromLatestRedirect(latestRedirect()))
            } catch (e: Exception) {
                Log.w(TAG, "Update check failed", e)
                // The automatic check runs on every launch, offline included - not worth an error.
                _state.value = if (silent) {
                    AppUpdateState.Idle
                } else {
                    AppUpdateState.Failed(context.getString(R.string.update_error_check))
                }
                return@launch
            }
            if (release == null) {
                clearDownloads(context, keep = null)
                lastUpToDateAt = System.currentTimeMillis()
                _state.value = AppUpdateState.UpToDate
                return@launch
            }
            download(context, release)
        }
    }

    private fun download(context: Context, release: ReleaseInfo) {
        val version = release.version.toString()
        val target = File(File(context.cacheDir, UPDATES_DIR), release.apkName)
        clearDownloads(context, keep = target)
        try {
            // Already fetched on an earlier launch (the user hadn't installed it yet). Only a
            // complete download is ever renamed to the final name, so existing means whole.
            if (!target.exists()) {
                _state.value = AppUpdateState.Downloading(version, 0f)
                val partial = File(target.parentFile, "${target.name}.part")
                downloadTo(release.apkUrl, partial) { progress ->
                    _state.value = AppUpdateState.Downloading(version, progress)
                }
                partial.renameTo(target)
            }
            if (!isValidUpdate(context, target)) {
                Log.w(TAG, "Downloaded ${release.apkName} is not a valid update for this build")
                target.delete()
                _state.value = AppUpdateState.Failed(context.getString(R.string.update_error_invalid_apk))
                return
            }
            Log.i(TAG, "Update $version downloaded and ready to install")
            _state.value = AppUpdateState.Ready(version, target)
        } catch (e: Exception) {
            Log.w(TAG, "Update download failed", e)
            _state.value = AppUpdateState.Failed(context.getString(R.string.update_error_download))
        }
    }

    /** Same package and a higher versionCode - the signature is checked by Android itself. */
    private fun isValidUpdate(context: Context, apk: File): Boolean {
        @Suppress("DEPRECATION")
        val info = context.packageManager.getPackageArchiveInfo(apk.path, 0) ?: return false
        return info.packageName == context.packageName &&
            PackageInfoCompat.getLongVersionCode(info) > BuildConfig.VERSION_CODE
    }

    fun install(context: Context) {
        val ready = _state.value as? AppUpdateState.Ready ?: return
        val appContext = context.applicationContext
        _state.value = AppUpdateState.Installing(ready.version, ready.apk)
        scope.launch {
            try {
                commitInstallSession(appContext, ready.apk)
            } catch (e: Exception) {
                Log.w(TAG, "Could not start the install session", e)
                _state.value = AppUpdateState.Failed(
                    appContext.getString(R.string.update_error_install, e.message.orEmpty()),
                )
            }
        }
    }

    private suspend fun commitInstallSession(context: Context, apk: File) = withContext(Dispatchers.IO) {
        val installer = context.packageManager.packageInstaller
        val params = PackageInstaller.SessionParams(PackageInstaller.SessionParams.MODE_FULL_INSTALL).apply {
            setAppPackageName(context.packageName)
            setSize(apk.length())
            if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.S) {
                setRequireUserAction(PackageInstaller.SessionParams.USER_ACTION_NOT_REQUIRED)
            }
        }
        val sessionId = installer.createSession(params)
        installer.openSession(sessionId).use { session ->
            session.openWrite("trombadario.apk", 0, apk.length()).use { out ->
                apk.inputStream().use { it.copyTo(out) }
                session.fsync(out)
            }
            val statusIntent = Intent(context, UpdateInstallReceiver::class.java)
                .setAction(ACTION_INSTALL_STATUS)
            // Mutable: the system fills in the status extras. Explicit intent, so that's allowed.
            val pendingIntent = PendingIntent.getBroadcast(
                context,
                sessionId,
                statusIntent,
                PendingIntent.FLAG_UPDATE_CURRENT or PendingIntent.FLAG_MUTABLE,
            )
            session.commit(pendingIntent.intentSender)
        }
    }

    /** Called by [UpdateInstallReceiver] when the install didn't go through. */
    internal fun onInstallFailed(context: Context, status: Int, message: String?) {
        val installing = _state.value as? AppUpdateState.Installing ?: return
        if (status == PackageInstaller.STATUS_FAILURE_ABORTED) {
            // The user dismissed the system dialog - leave the update on offer.
            _state.value = AppUpdateState.Ready(installing.version, installing.apk)
            return
        }
        val reason = when (status) {
            PackageInstaller.STATUS_FAILURE_CONFLICT, PackageInstaller.STATUS_FAILURE_INCOMPATIBLE ->
                context.getString(R.string.update_error_signature)
            else -> message.orEmpty()
        }
        _state.value = AppUpdateState.Failed(context.getString(R.string.update_error_install, reason))
    }

    private fun clearDownloads(context: Context, keep: File?) {
        val dir = File(context.cacheDir, UPDATES_DIR)
        dir.mkdirs()
        dir.listFiles()?.filter { it != keep }?.forEach { it.delete() }
    }

    private fun request(url: String, accept: String) = Request.Builder()
        .url(url)
        // GitHub's API rejects requests without a User-Agent.
        .header("User-Agent", "Trombadario-Android")
        .header("Accept", accept)
        .build()

    /** Where github.com's "latest release" link points (see [ReleaseParser]). */
    private fun latestRedirect(): String? {
        val head = Request.Builder().url(ReleaseParser.LATEST_URL).head()
            .header("User-Agent", "Trombadario-Android")
            .build()
        return noRedirects.newCall(head).execute().use { response ->
            if (!response.isRedirect) error("HTTP ${response.code}")
            response.header("Location")
        }
    }

    /** The asset URL redirects to GitHub's CDN (https -> https), which OkHttp follows. */
    private fun downloadTo(url: String, file: File, onProgress: (Float) -> Unit) {
        http.newCall(request(url, "application/octet-stream")).execute().use { response ->
            if (!response.isSuccessful) error("HTTP ${response.code}")
            val body = response.body ?: error("Empty body")
            val total = body.contentLength()
            var written = 0L
            var lastReported = -1
            body.byteStream().use { input ->
                file.outputStream().use { output ->
                    val buffer = ByteArray(64 * 1024)
                    while (true) {
                        val read = input.read(buffer)
                        if (read < 0) break
                        output.write(buffer, 0, read)
                        written += read
                        if (total > 0) {
                            val percent = (written * 100 / total).toInt()
                            if (percent != lastReported) {
                                lastReported = percent
                                onProgress(percent / 100f)
                            }
                        }
                    }
                }
            }
            if (total > 0 && written != total) error("Size mismatch: $written != $total")
        }
    }
}
