package com.goldendarkness.phonemic

import android.app.Notification
import android.app.NotificationChannel
import android.app.NotificationManager
import android.app.PendingIntent
import android.app.Service
import android.content.Intent
import android.media.AudioFormat
import android.media.AudioRecord
import android.media.MediaRecorder
import android.os.Binder
import android.os.IBinder
import android.util.Log
import kotlinx.coroutines.*
import java.util.concurrent.CountDownLatch
import java.util.concurrent.TimeUnit

class AudioCaptureService : Service() {

    companion object {
        private const val TAG = "AudioCaptureService"
        private const val CHANNEL_ID = "phone_mic_channel"
        private const val NOTIFICATION_ID = 1
        private const val SAMPLE_RATE = 16000
        private const val CHANNEL_CONFIG = AudioFormat.CHANNEL_IN_MONO
        private const val AUDIO_FORMAT = AudioFormat.ENCODING_PCM_16BIT
    }

    private val binder = LocalBinder()
    private var audioRecord: AudioRecord? = null
    private var webSocketClient: WebSocketClient? = null
    private var captureJob: Job? = null
    private val serviceScope = CoroutineScope(Dispatchers.IO + SupervisorJob())

    @Volatile
    var isCapturing: Boolean = false
        private set

    var onVolumeChanged: ((Float) -> Unit)? = null
    var onStatusChanged: ((String) -> Unit)? = null
    var onError: ((String) -> Unit)? = null

    inner class LocalBinder : Binder() {
        fun getService(): AudioCaptureService = this@AudioCaptureService
    }

    override fun onBind(intent: Intent): IBinder = binder

    override fun onCreate() {
        super.onCreate()
        createNotificationChannel()
    }

    override fun onStartCommand(intent: Intent?, flags: Int, startId: Int): Int {
        return START_STICKY
    }

    override fun onDestroy() {
        stopCapture()
        serviceScope.cancel()
        super.onDestroy()
    }

    private fun createAudioRecord(): AudioRecord? {
        val minBuffer = AudioRecord.getMinBufferSize(SAMPLE_RATE, CHANNEL_CONFIG, AUDIO_FORMAT)
        if (minBuffer == AudioRecord.ERROR || minBuffer == AudioRecord.ERROR_BAD_VALUE) {
            Log.e(TAG, "getMinBufferSize failed: $minBuffer")
            return null
        }

        val frameSize = 2
        val bufferSize = ((minBuffer / frameSize) + 4) * frameSize * 2

        val sources = intArrayOf(
            MediaRecorder.AudioSource.VOICE_COMMUNICATION,
            MediaRecorder.AudioSource.MIC,
        )

        for (src in sources) {
            val name = if (src == MediaRecorder.AudioSource.VOICE_COMMUNICATION) "VOICE_COMM" else "MIC"
            try {
                Log.d(TAG, "Trying $name bufferSize=$bufferSize")
                val record = AudioRecord(src, SAMPLE_RATE, CHANNEL_CONFIG, AUDIO_FORMAT, bufferSize)
                if (record.state == AudioRecord.STATE_INITIALIZED) {
                    Log.i(TAG, "AudioRecord OK: $name")
                    return record
                }
                Log.w(TAG, "$name init failed state=${record.state}")
                record.release()
            } catch (e: Exception) {
                Log.e(TAG, "$name exception: ${e.message}")
            }
        }

        Log.e(TAG, "All audio sources failed")
        return null
    }

    fun startCapture(host: String, port: Int) {
        // Always clean up previous state first
        cleanupCapture()

        onStatusChanged?.invoke("Initializing mic...")
        startForeground(NOTIFICATION_ID, buildNotification("Connecting..."))

        try {
            audioRecord = createAudioRecord()
            if (audioRecord == null) {
                onError?.invoke("Gagal inisialisasi microphone")
                return
            }

            webSocketClient = WebSocketClient(
                host = host,
                port = port,
                onConnected = {
                    onStatusChanged?.invoke("Connected to $host:$port")
                },
                onDisconnected = { reason ->
                    Log.w(TAG, "WebSocket disconnected: $reason")
                    if (isCapturing) {
                        onError?.invoke("Koneksi terputus: $reason")
                        cleanupCapture()
                        onStatusChanged?.invoke("Disconnected")
                    }
                },
                onError = { error ->
                    Log.e(TAG, "WebSocket error: $error")
                    if (isCapturing) {
                        onError?.invoke(error)
                        cleanupCapture()
                        onStatusChanged?.invoke("Connection failed")
                    }
                }
            )

            webSocketClient?.connect()

            audioRecord?.startRecording()
            if (audioRecord?.recordingState != AudioRecord.RECORDSTATE_RECORDING) {
                onError?.invoke("Gagal start recording")
                cleanupCapture()
                return
            }

            isCapturing = true

            captureJob = serviceScope.launch {
                val buffer = ByteArray(640)
                while (isActive && isCapturing) {
                    val rec = audioRecord ?: break
                    val bytesRead = try {
                        rec.read(buffer, 0, buffer.size)
                    } catch (e: Exception) {
                        Log.e(TAG, "AudioRecord.read exception: ${e.message}")
                        -1
                    }

                    if (bytesRead > 0) {
                        var sum = 0.0
                        for (i in 0 until bytesRead step 2) {
                            val sample = (buffer[i].toInt() and 0xFF) or (buffer[i + 1].toInt() shl 8)
                            sum += sample.toDouble() * sample.toDouble()
                        }
                        val rms = Math.sqrt(sum / (bytesRead / 2)).toFloat() / 32768f
                        withContext(Dispatchers.Main) {
                            onVolumeChanged?.invoke(rms)
                        }
                        val audioData = buffer.copyOf(bytesRead)
                        webSocketClient?.sendAudio(audioData)
                    } else if (bytesRead < 0) {
                        if (isCapturing) {
                            Log.w(TAG, "AudioRecord.read returned $bytesRead, stopping")
                        }
                        break
                    }
                }
                Log.d(TAG, "Capture loop ended")
            }

            onStatusChanged?.invoke("Streaming...")
        } catch (e: SecurityException) {
            onError?.invoke("Izin RECORD_AUDIO belum diberikan")
            cleanupCapture()
        } catch (e: Exception) {
            Log.e(TAG, "startCapture error", e)
            onError?.invoke("Error: ${e.message}")
            cleanupCapture()
        }
    }

    private fun cleanupCapture() {
        isCapturing = false

        // Stop capture loop FIRST — let it finish reading
        captureJob?.cancel()
        runBlocking {
            try {
                withTimeout(1000) { captureJob?.join() }
            } catch (_: Exception) {}
        }
        captureJob = null

        // Now safe to stop + release AudioRecord
        try { audioRecord?.stop() } catch (_: Exception) {}
        try { audioRecord?.release() } catch (_: Exception) {}
        audioRecord = null

        // Disconnect WebSocket
        webSocketClient?.disconnect()
        webSocketClient = null
    }

    fun stopCapture() {
        cleanupCapture()
        onStatusChanged?.invoke("Stopped")
        stopForeground(STOP_FOREGROUND_REMOVE)
        stopSelf()
    }

    private fun createNotificationChannel() {
        val channel = NotificationChannel(
            CHANNEL_ID,
            "Phone Mic",
            NotificationManager.IMPORTANCE_LOW
        ).apply {
            description = "Phone microphone streaming"
        }
        val manager = getSystemService(NotificationManager::class.java)
        manager.createNotificationChannel(channel)
    }

    private fun buildNotification(text: String): Notification {
        val intent = Intent(this, MainActivity::class.java)
        val pendingIntent = PendingIntent.getActivity(
            this, 0, intent, PendingIntent.FLAG_IMMUTABLE
        )
        return Notification.Builder(this, CHANNEL_ID)
            .setContentTitle("PhoneMic")
            .setContentText(text)
            .setSmallIcon(android.R.drawable.ic_btn_speak_now)
            .setContentIntent(pendingIntent)
            .setOngoing(true)
            .build()
    }
}
