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

        // Align to frame boundary (2 bytes per sample for 16-bit)
        val frameSize = 2
        val bufferSize = ((minBuffer / frameSize) + 4) * frameSize * 2

        // Try VOICE_COMMUNICATION first (hardware AEC), fallback to MIC
        val sources = intArrayOf(
            MediaRecorder.AudioSource.VOICE_COMMUNICATION,
            MediaRecorder.AudioSource.MIC,
        )

        for (src in sources) {
            val sourceName = if (src == MediaRecorder.AudioSource.VOICE_COMMUNICATION) "VOICE_COMMUNICATION" else "MIC"
            try {
                Log.d(TAG, "Trying AudioRecord source=$sourceName bufferSize=$bufferSize")
                val record = AudioRecord(src, SAMPLE_RATE, CHANNEL_CONFIG, AUDIO_FORMAT, bufferSize)
                if (record.state == AudioRecord.STATE_INITIALIZED) {
                    Log.i(TAG, "AudioRecord initialized with $sourceName")
                    return record
                }
                Log.w(TAG, "AudioRecord $sourceName state=${record.state}, releasing")
                record.release()
            } catch (e: Exception) {
                Log.e(TAG, "AudioRecord $sourceName failed: ${e.message}")
            }
        }

        Log.e(TAG, "All AudioRecord sources failed")
        return null
    }

    fun startCapture(host: String, port: Int) {
        if (isCapturing) return

        onStatusChanged?.invoke("Initializing mic...")

        // Android requires startForeground() within 5s of startForegroundService()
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
                    onStatusChanged?.invoke("Disconnected: $reason")
                    stopCapture()
                },
                onError = { error ->
                    onError?.invoke(error)
                    stopCapture()
                }
            )

            webSocketClient?.connect()

            audioRecord?.startRecording()
            if (audioRecord?.recordingState != AudioRecord.RECORDSTATE_RECORDING) {
                onError?.invoke("Gagal start recording")
                stopCapture()
                return
            }

            isCapturing = true

            captureJob = serviceScope.launch {
                // 20ms chunks: 320 samples * 2 bytes = 640 bytes
                val buffer = ByteArray(640)
                while (isActive && isCapturing) {
                    val bytesRead = audioRecord?.read(buffer, 0, buffer.size) ?: -1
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
                        Log.e(TAG, "AudioRecord.read error: $bytesRead")
                        withContext(Dispatchers.Main) {
                            onError?.invoke("Mic read error: $bytesRead")
                        }
                        break
                    }
                }
            }

            onStatusChanged?.invoke("Streaming...")
        } catch (e: SecurityException) {
            onError?.invoke("Izin RECORD_AUDIO belum diberikan")
        } catch (e: Exception) {
            Log.e(TAG, "startCapture error", e)
            onError?.invoke("Error: ${e.message}")
        }
    }

    fun stopCapture() {
        isCapturing = false
        captureJob?.cancel()
        captureJob = null

        try {
            audioRecord?.stop()
        } catch (_: Exception) {}
        try {
            audioRecord?.release()
        } catch (_: Exception) {}
        audioRecord = null

        webSocketClient?.disconnect()
        webSocketClient = null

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
