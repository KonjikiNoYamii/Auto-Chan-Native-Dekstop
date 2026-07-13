package com.goldendarkness.phonemic

import android.Manifest
import android.content.ComponentName
import android.content.Context
import android.content.Intent
import android.content.ServiceConnection
import android.content.pm.PackageManager
import android.graphics.Color
import android.os.Bundle
import android.os.IBinder
import android.widget.Button
import android.widget.EditText
import android.widget.LinearLayout
import android.widget.ProgressBar
import android.widget.TextView
import androidx.appcompat.app.AppCompatActivity
import androidx.core.app.ActivityCompat
import androidx.core.content.ContextCompat

class MainActivity : AppCompatActivity() {

    companion object {
        private const val PERMISSION_REQUEST = 100
    }

    private lateinit var ipInput: EditText
    private lateinit var portInput: EditText
    private lateinit var connectBtn: Button
    private lateinit var disconnectBtn: Button
    private lateinit var statusText: TextView
    private lateinit var volumeBar: ProgressBar
    private lateinit var volumeLabel: TextView

    private var audioService: AudioCaptureService? = null
    private var bound = false

    private val connection = object : ServiceConnection {
        override fun onServiceConnected(name: ComponentName, service: IBinder) {
            val binder = service as AudioCaptureService.LocalBinder
            audioService = binder.getService()
            bound = true
            setupServiceCallbacks()
        }

        override fun onServiceDisconnected(name: ComponentName) {
            audioService = null
            bound = false
        }
    }

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)

        // Build UI programmatically (no XML dependency issues)
        val rootLayout = LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL
            setPadding(48, 48, 48, 48)
            setBackgroundColor(Color.parseColor("#1A1A2E"))
            layoutParams = LinearLayout.LayoutParams(
                LinearLayout.LayoutParams.MATCH_PARENT,
                LinearLayout.LayoutParams.MATCH_PARENT
            )
        }

        // Title
        val titleText = TextView(this).apply {
            text = "PhoneMic"
            textSize = 28f
            setTextColor(Color.WHITE)
            setPadding(0, 0, 0, 32)
        }
        rootLayout.addView(titleText)

        // IP input
        ipInput = EditText(this).apply {
            hint = "PC IP (e.g. 192.168.1.42)"
            setTextColor(Color.WHITE)
            setHintTextColor(Color.GRAY)
            setBackgroundColor(Color.parseColor("#2A2A4E"))
            setPadding(24, 16, 24, 16)
            textSize = 16f
        }
        rootLayout.addView(ipInput)

        // Port input
        portInput = EditText(this).apply {
            hint = "Port (default: 8765)"
            setText("8765")
            setTextColor(Color.WHITE)
            setHintTextColor(Color.GRAY)
            setBackgroundColor(Color.parseColor("#2A2A4E"))
            setPadding(24, 16, 24, 16)
            textSize = 16f
        }
        rootLayout.addView(portInput)

        // Connect button
        connectBtn = Button(this).apply {
            text = "Connect"
            setTextColor(Color.WHITE)
            setBackgroundColor(Color.parseColor("#4CAF50"))
            setPadding(24, 16, 24, 16)
        }
        connectBtn.setOnClickListener { onConnect() }
        rootLayout.addView(connectBtn)

        // Disconnect button
        disconnectBtn = Button(this).apply {
            text = "Disconnect"
            setTextColor(Color.WHITE)
            setBackgroundColor(Color.parseColor("#F44336"))
            setPadding(24, 16, 24, 16)
            isEnabled = false
        }
        disconnectBtn.setOnClickListener { onDisconnect() }
        rootLayout.addView(disconnectBtn)

        // Status
        statusText = TextView(this).apply {
            text = "Status: Disconnected"
            setTextColor(Color.GRAY)
            textSize = 18f
            setPadding(0, 32, 0, 8)
        }
        rootLayout.addView(statusText)

        // Volume bar
        volumeBar = ProgressBar(this, null, android.R.attr.progressBarStyleHorizontal).apply {
            max = 100
            progress = 0
            setPadding(0, 16, 0, 0)
        }
        rootLayout.addView(volumeBar)

        volumeLabel = TextView(this).apply {
            text = "Volume: 0%"
            setTextColor(Color.GRAY)
            textSize = 14f
        }
        rootLayout.addView(volumeLabel)

        setContentView(rootLayout)

        // Request permissions
        requestPermissions()

        // Start service
        Intent(this, AudioCaptureService::class.java).also { intent ->
            startForegroundService(intent)
        }
        bindService(Intent(this, AudioCaptureService::class.java), connection, Context.BIND_AUTO_CREATE)
    }

    override fun onDestroy() {
        if (bound) {
            unbindService(connection)
            bound = false
        }
        super.onDestroy()
    }

    private fun setupServiceCallbacks() {
        audioService?.onStatusChanged = { status ->
            runOnUiThread {
                statusText.text = "Status: $status"
                statusText.setTextColor(
                    if (status.startsWith("Connected") || status.startsWith("Capturing"))
                        Color.parseColor("#4CAF50")
                    else Color.GRAY
                )
            }
        }

        audioService?.onVolumeChanged = { volume ->
            runOnUiThread {
                val percent = (volume * 100).toInt().coerceIn(0, 100)
                volumeBar.progress = percent
                volumeLabel.text = "Volume: $percent%"
            }
        }

        audioService?.onError = { error ->
            runOnUiThread {
                statusText.text = "Error: $error"
                statusText.setTextColor(Color.RED)
            }
        }
    }

    private fun onConnect() {
        val ip = ipInput.text.toString().trim()
        val port = portInput.text.toString().trim().toIntOrNull() ?: 8765

        if (ip.isEmpty()) {
            ipInput.error = "Masukkan IP PC"
            return
        }

        connectBtn.isEnabled = false
        disconnectBtn.isEnabled = true
        audioService?.startCapture(ip, port)
    }

    private fun onDisconnect() {
        audioService?.stopCapture()
        connectBtn.isEnabled = true
        disconnectBtn.isEnabled = false
    }

    private fun requestPermissions() {
        val permissions = mutableListOf(
            Manifest.permission.RECORD_AUDIO
        )

        if (android.os.Build.VERSION.SDK_INT >= 33) {
            permissions.add(Manifest.permission.POST_NOTIFICATIONS)
        }

        val needed = permissions.filter {
            ContextCompat.checkSelfPermission(this, it) != PackageManager.PERMISSION_GRANTED
        }

        if (needed.isNotEmpty()) {
            ActivityCompat.requestPermissions(this, needed.toTypedArray(), PERMISSION_REQUEST)
        }
    }

    override fun onRequestPermissionsResult(
        requestCode: Int, permissions: Array<out String>, grantResults: IntArray
    ) {
        super.onRequestPermissionsResult(requestCode, permissions, grantResults)
        if (requestCode == PERMISSION_REQUEST) {
            val denied = permissions.zip(grantResults.toList()).filter { it.second != PackageManager.PERMISSION_GRANTED }
            if (denied.isNotEmpty()) {
                statusText.text = "Izin ditolak: ${denied.map { it.first }.joinToString()}"
                statusText.setTextColor(Color.RED)
            }
        }
    }
}
