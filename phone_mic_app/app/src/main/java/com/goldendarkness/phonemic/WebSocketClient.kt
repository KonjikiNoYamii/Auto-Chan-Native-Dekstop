package com.goldendarkness.phonemic

import android.util.Log
import okhttp3.OkHttpClient
import okhttp3.Request
import okhttp3.Response
import okhttp3.WebSocket
import okhttp3.WebSocketListener
import okio.ByteString
import okio.ByteString.Companion.toByteString
import java.util.concurrent.TimeUnit

class WebSocketClient(
    private val host: String,
    private val port: Int,
    private val onConnected: () -> Unit,
    private val onDisconnected: (String) -> Unit,
    private val onError: (String) -> Unit
) {
    companion object {
        private const val TAG = "WebSocketClient"
    }

    private val client = OkHttpClient.Builder()
        .readTimeout(0, TimeUnit.MILLISECONDS)
        .connectTimeout(5, TimeUnit.SECONDS)
        .build()

    private var webSocket: WebSocket? = null
    private var connected = false

    val isConnected: Boolean get() = connected

    fun connect() {
        // OkHttp requires http:// or https:// for WebSocket upgrade
        val url = "http://$host:$port/"
        Log.d(TAG, "Connecting to $url")
        val request = Request.Builder()
            .url(url)
            .build()

        webSocket = client.newWebSocket(request, object : WebSocketListener() {
            override fun onOpen(webSocket: WebSocket, response: Response) {
                connected = true
                Log.i(TAG, "Connected to $host:$port")
                onConnected()
            }

            override fun onMessage(webSocket: WebSocket, bytes: ByteString) {
                // Server responses if needed
            }

            override fun onClosing(webSocket: WebSocket, code: Int, reason: String) {
                webSocket.close(1000, null)
                connected = false
                onDisconnected("Closing: $reason")
            }

            override fun onClosed(webSocket: WebSocket, code: Int, reason: String) {
                connected = false
                onDisconnected("Closed: $reason")
            }

            override fun onFailure(webSocket: WebSocket, t: Throwable, response: Response?) {
                connected = false
                val msg = "Connection failed: ${t.message ?: "unknown error"}"
                Log.e(TAG, msg)
                onError(msg)
            }
        })
    }

    fun sendAudio(pcmData: ByteArray) {
        webSocket?.send(pcmData.toByteString(0, pcmData.size))
    }

    fun disconnect() {
        webSocket?.close(1000, "User disconnect")
        webSocket = null
        connected = false
    }
}
