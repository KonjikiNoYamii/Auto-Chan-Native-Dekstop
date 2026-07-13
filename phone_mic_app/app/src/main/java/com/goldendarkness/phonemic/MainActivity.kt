package com.goldendarkness.phonemic

import android.Manifest
import android.content.ComponentName
import android.content.Context
import android.content.Intent
import android.content.ServiceConnection
import android.content.pm.PackageManager
import android.graphics.Color
import android.graphics.Typeface
import android.os.Bundle
import android.os.IBinder
import android.text.method.PasswordTransformationMethod
import android.util.TypedValue
import android.view.Gravity
import android.view.View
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
    private lateinit var statusDot: TextView
    private lateinit var volumeBar: ProgressBar
    private lateinit var errorText: TextView
    private lateinit var helpText: TextView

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

        val dp = { value: Int -> TypedValue.applyDimension(TypedValue.COMPLEX_UNIT_DIP, value.toFloat(), resources.displayMetrics).toInt() }
        val pad = dp(24)

        val root = LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL
            setPadding(pad, dp(40), pad, pad)
            setBackgroundColor(Color.parseColor("#121212"))
            layoutParams = LinearLayout.LayoutParams(LinearLayout.LayoutParams.MATCH_PARENT, LinearLayout.LayoutParams.MATCH_PARENT)
        }

        // ── Header ──
        root.addView(TextView(this).apply {
            text = "PhoneMic"
            setTextColor(Color.WHITE)
            textSize = 28f
            typeface = Typeface.DEFAULT_BOLD
        })
        root.addView(TextView(this).apply {
            text = "Jadikan HP sebagai microphone PC"
            setTextColor(Color.parseColor("#888888"))
            textSize = 14f
            setPadding(0, dp(4), 0, dp(24))
        })

        // ── Status Card ──
        val statusCard = LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL
            setPadding(dp(20), dp(20), dp(20), dp(20))
            setBackgroundColor(Color.parseColor("#1E1E2E"))
            val params = LinearLayout.LayoutParams(LinearLayout.LayoutParams.MATCH_PARENT, LinearLayout.LayoutParams.WRAP_CONTENT)
            params.bottomMargin = dp(16)
            layoutParams = params
        }

        val statusRow = LinearLayout(this).apply {
            orientation = LinearLayout.HORIZONTAL
            gravity = Gravity.CENTER_VERTICAL
        }

        statusDot = TextView(this).apply {
            text = "\u25CF"
            setTextColor(Color.parseColor("#555555"))
            textSize = 24f
            setPadding(0, 0, dp(12), 0)
        }
        statusRow.addView(statusDot)

        statusText = TextView(this).apply {
            text = "Disconnected"
            setTextColor(Color.parseColor("#666666"))
            textSize = 18f
            typeface = Typeface.DEFAULT_BOLD
        }
        statusRow.addView(statusText)
        statusCard.addView(statusRow)

        volumeBar = ProgressBar(this, null, android.R.attr.progressBarStyleHorizontal).apply {
            max = 100
            progress = 0
            val params = LinearLayout.LayoutParams(LinearLayout.LayoutParams.MATCH_PARENT, dp(4))
            params.topMargin = dp(12)
            layoutParams = params
            progressTintList = android.content.res.ColorStateList.valueOf(Color.parseColor("#4CAF50"))
            progressBackgroundTintList = android.content.res.ColorStateList.valueOf(Color.parseColor("#2A2A3E"))
        }
        statusCard.addView(volumeBar)

        errorText = TextView(this).apply {
            setTextColor(Color.parseColor("#F44336"))
            textSize = 13f
            visibility = View.GONE
            setPadding(0, dp(8), 0, 0)
        }
        statusCard.addView(errorText)

        root.addView(statusCard)

        // ── Server IP Card ──
        val ipCard = LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL
            setPadding(dp(20), dp(20), dp(20), dp(20))
            setBackgroundColor(Color.parseColor("#1E1E2E"))
            val params = LinearLayout.LayoutParams(LinearLayout.LayoutParams.MATCH_PARENT, LinearLayout.LayoutParams.WRAP_CONTENT)
            params.bottomMargin = dp(16)
            layoutParams = params
        }

        ipCard.addView(TextView(this).apply {
            text = "Server"
            setTextColor(Color.parseColor("#DAA520"))
            textSize = 16f
            typeface = Typeface.DEFAULT_BOLD
            setPadding(0, 0, 0, dp(12))
        })

        // IP row
        val ipRow = LinearLayout(this).apply {
            orientation = LinearLayout.HORIZONTAL
            gravity = Gravity.CENTER_VERTICAL
        }
        ipRow.addView(TextView(this).apply {
            text = "IP:  "
            setTextColor(Color.parseColor("#999999"))
            textSize = 15f
        })
        ipInput = EditText(this).apply {
            hint = "192.168.x.x"
            setTextColor(Color.WHITE)
            setHintTextColor(Color.parseColor("#555555"))
            setBackgroundColor(Color.parseColor("#2A2A3E"))
            setPadding(dp(12), dp(8), dp(12), dp(8))
            textSize = 15f
            isSingleLine = true
            inputType = android.text.InputType.TYPE_CLASS_TEXT
        }
        ipInput.layoutParams = LinearLayout.LayoutParams(0, LinearLayout.LayoutParams.WRAP_CONTENT, 1f)
        ipRow.addView(ipInput)
        ipCard.addView(ipRow)

        // Port row
        val portRow = LinearLayout(this).apply {
            orientation = LinearLayout.HORIZONTAL
            gravity = Gravity.CENTER_VERTICAL
            val params = LinearLayout.LayoutParams(LinearLayout.LayoutParams.MATCH_PARENT, LinearLayout.LayoutParams.WRAP_CONTENT)
            params.topMargin = dp(8)
            layoutParams = params
        }
        portRow.addView(TextView(this).apply {
            text = "Port: "
            setTextColor(Color.parseColor("#999999"))
            textSize = 15f
        })
        portInput = EditText(this).apply {
            setText("8765")
            setTextColor(Color.WHITE)
            setBackgroundColor(Color.parseColor("#2A2A3E"))
            setPadding(dp(12), dp(8), dp(12), dp(8))
            textSize = 15f
            isSingleLine = true
            inputType = android.text.InputType.TYPE_CLASS_NUMBER
        }
        portInput.layoutParams = LinearLayout.LayoutParams(0, LinearLayout.LayoutParams.WRAP_CONTENT, 1f)
        portRow.addView(portInput)
        ipCard.addView(portRow)

        root.addView(ipCard)

        // ── Buttons ──
        connectBtn = Button(this).apply {
            text = "CONNECT"
            setTextColor(Color.WHITE)
            setBackgroundColor(Color.parseColor("#4CAF50"))
            textSize = 16f
            typeface = Typeface.DEFAULT_BOLD
            val params = LinearLayout.LayoutParams(LinearLayout.LayoutParams.MATCH_PARENT, dp(52))
            params.bottomMargin = dp(8)
            layoutParams = params
        }
        connectBtn.setOnClickListener { onConnect() }
        root.addView(connectBtn)

        disconnectBtn = Button(this).apply {
            text = "DISCONNECT"
            setTextColor(Color.WHITE)
            setBackgroundColor(Color.parseColor("#F44336"))
            textSize = 16f
            typeface = Typeface.DEFAULT_BOLD
            isEnabled = false
            val params = LinearLayout.LayoutParams(LinearLayout.LayoutParams.MATCH_PARENT, dp(52))
            layoutParams = params
        }
        disconnectBtn.setOnClickListener { onDisconnect() }
        root.addView(disconnectBtn)

        // ── Help ──
        helpText = TextView(this).apply {
            text = "1. Tekan Start di PC\n2. Ketik IP PC di atas\n3. Tekan Connect\n4. Bicara!"
            setTextColor(Color.parseColor("#666666"))
            textSize = 13f
            setPadding(0, dp(24), 0, 0)
        }
        root.addView(helpText)

        setContentView(root)

        requestPermissions()
        Intent(this, AudioCaptureService::class.java).also { startForegroundService(it) }
        bindService(Intent(this, AudioCaptureService::class.java), connection, Context.BIND_AUTO_CREATE)
    }

    override fun onDestroy() {
        if (bound) { unbindService(connection); bound = false }
        super.onDestroy()
    }

    private fun setupServiceCallbacks() {
        audioService?.onStatusChanged = { status ->
            runOnUiThread {
                when {
                    status.startsWith("Streaming") || status.startsWith("Connected") -> {
                        statusDot.setTextColor(Color.parseColor("#4CAF50"))
                        statusText.text = status
                        statusText.setTextColor(Color.parseColor("#4CAF50"))
                        errorText.visibility = View.GONE
                    }
                    status.startsWith("Initializing") || status.startsWith("Connecting") -> {
                        statusDot.setTextColor(Color.parseColor("#FFC107"))
                        statusText.text = status
                        statusText.setTextColor(Color.parseColor("#FFC107"))
                        errorText.visibility = View.GONE
                    }
                    else -> {
                        statusDot.setTextColor(Color.parseColor("#555555"))
                        statusText.text = status
                        statusText.setTextColor(Color.parseColor("#666666"))
                    }
                }
            }
        }

        audioService?.onVolumeChanged = { volume ->
            runOnUiThread {
                val percent = (volume * 300).toInt().coerceIn(0, 100)
                volumeBar.progress = percent
            }
        }

        audioService?.onError = { error ->
            runOnUiThread {
                errorText.text = error
                errorText.visibility = View.VISIBLE
                statusDot.setTextColor(Color.parseColor("#F44336"))
                statusText.text = "Error"
                statusText.setTextColor(Color.parseColor("#F44336"))
                connectBtn.isEnabled = true
                disconnectBtn.isEnabled = false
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

        errorText.visibility = View.GONE
        statusDot.setTextColor(Color.parseColor("#FFC107"))
        statusText.text = "Connecting..."
        statusText.setTextColor(Color.parseColor("#FFC107"))
        connectBtn.isEnabled = false
        disconnectBtn.isEnabled = true
        audioService?.startCapture(ip, port)
    }

    private fun onDisconnect() {
        audioService?.stopCapture()
        connectBtn.isEnabled = true
        disconnectBtn.isEnabled = false
        statusDot.setTextColor(Color.parseColor("#555555"))
        statusText.text = "Disconnected"
        statusText.setTextColor(Color.parseColor("#666666"))
        volumeBar.progress = 0
    }

    private fun requestPermissions() {
        val permissions = mutableListOf(Manifest.permission.RECORD_AUDIO)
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

    override fun onRequestPermissionsResult(requestCode: Int, permissions: Array<out String>, grantResults: IntArray) {
        super.onRequestPermissionsResult(requestCode, permissions, grantResults)
        if (requestCode == PERMISSION_REQUEST) {
            val denied = permissions.zip(grantResults.toList()).filter { it.second != PackageManager.PERMISSION_GRANTED }
            if (denied.isNotEmpty()) {
                errorText.text = "Izin ditolak: ${denied.map { it.first }.joinToString()}"
                errorText.visibility = View.VISIBLE
            }
        }
    }
}
