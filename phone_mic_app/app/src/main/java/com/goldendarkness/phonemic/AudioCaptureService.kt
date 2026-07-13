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
import android.os.Build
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

    fun startCapture(host: String, port: Int) {
        if (isCapturing) return

        val bufferSize = AudioRecord.getMinBufferSize(SAMPLE_RATE, CHANNEL_CONFIG, AUDIO_FORMAT)
        val actualBufferSize = maxOf(bufferSize, SAMPLE_RATE * 2 / 10) // at least 100ms

        try {
            audioRecord = AudioRecord(
                MediaRecorder.AudioSource.VOICE_COMMUNICATION,
                SAMPLE_RATE,
                CHANNEL_CONFIG,
                AUDIO_FORMAT,
                actualBufferSize
            )

            if (audioRecord?.state != AudioRecord.STATE_INITIALIZED) {
                onError?.invoke("AudioRecord gagal inisialisasi")
                return
            }

            webSocketClient = WebSocketClient(
                host = host,
                port = port,
                onConnected = {
                    onStatusChanged?.invoke("Connected")
                    startForeground(NOTIFICATION_ID, buildNotification("Streaming audio..."))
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
            isCapturing = true

            captureJob = serviceScope.launch {
                val buffer = ByteArray(320) // 10ms at 16kHz (160 samples * 2 bytes)
                while (isActive && isCapturing) {
                    val bytesRead = audioRecord?.read(buffer, 0, buffer.size) ?: 0
                    if (bytesRead > 0) {
                        // Calculate RMS volume for UI
                        var sum = 0.0
                        for (i in 0 until bytesRead step 2) {
                            val sample = (buffer[i].toInt() and 0xFF) or (buffer[i + 1].toInt() shl 8)
                            sum += sample.toDouble() * sample.toDouble()
                        }
                        val rms = Math.sqrt(sum / (bytesRead / 2)).toFloat() / 32768f
                        withContext(Dispatchers.Main) {
                            onVolumeChanged?.invoke(rms)
                        }

                        // Send audio data
                        val audioData = buffer.copyOf(bytesRead)
                        webSocketClient?.sendAudio(audioData)
                    }
                }
            }

            onStatusChanged?.invoke("Capturing...")
        } catch (e: SecurityException) {
            onError?.invoke("Izin RECORD_AUDIO belum diberikan")
        } catch (e: Exception) {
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
        audioRecord?.release()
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
