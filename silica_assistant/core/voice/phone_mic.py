"""
PhoneMic Manager

Manages the WebSocket server that receives audio from the Android PhoneMic app.
Provides audio chunks to the voice system via thread-safe queue.Queue.

Usage:
    from silica_assistant.core.voice.phone_mic import PhoneMic

    mic = PhoneMic()
    mic.start(port=8765)
    # Audio chunks are now available in mic.audio_queue
    chunk = mic.get_audio_chunk(timeout=0.5)
"""

import logging
import queue
import threading
from typing import Optional

logger = logging.getLogger(__name__)


class PhoneMic:
    """Manages PhoneMic WebSocket server and audio pipeline."""

    def __init__(self):
        self._running = False
        self._port = 8765
        self._host = "0.0.0.0"
        self.audio_queue: queue.Queue = queue.Queue(maxsize=500)
        self._connected_clients = 0
        self._server_thread: Optional[threading.Thread] = None

    @property
    def is_running(self) -> bool:
        return self._running

    @property
    def port(self) -> int:
        return self._port

    def start(self, port: int = 8765, host: str = "0.0.0.0") -> bool:
        if self._running:
            logger.warning("PhoneMic server already running")
            return False

        self._port = port
        self._host = host

        try:
            self._server_thread = threading.Thread(
                target=self._run_server, daemon=True
            )
            self._server_thread.start()
            self._running = True
            logger.info(f"PhoneMic server started on {host}:{port}")
            return True
        except Exception as e:
            logger.error(f"Failed to start PhoneMic server: {e}")
            return False

    def _run_server(self):
        import asyncio

        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)

        import websockets

        async def handler(websocket):
            self._connected_clients += 1
            logger.info(f"Android client connected (total: {self._connected_clients})")

            try:
                async for message in websocket:
                    if isinstance(message, bytes):
                        try:
                            self.audio_queue.put_nowait(message)
                        except queue.Full:
                            # Drop oldest to make room
                            try:
                                self.audio_queue.get_nowait()
                            except queue.Empty:
                                pass
                            self.audio_queue.put_nowait(message)
            except websockets.exceptions.ConnectionClosed:
                pass
            finally:
                self._connected_clients -= 1
                logger.info(f"Android client disconnected (total: {self._connected_clients})")

        async def run():
            async with websockets.serve(handler, self._host, self._port):
                logger.info(f"PhoneMic WebSocket server running on ws://{self._host}:{self._port}")
                await asyncio.Future()

        try:
            loop.run_until_complete(run())
        except Exception as e:
            logger.error(f"PhoneMic server error: {e}")
        finally:
            loop.close()

    def stop(self):
        if not self._running:
            return
        self._running = False
        logger.info("PhoneMic server stopped")

    def get_audio_chunk(self, timeout: float = 0.5) -> Optional[bytes]:
        """Get next audio chunk. Thread-safe, blocking with timeout."""
        try:
            return self.audio_queue.get(timeout=timeout)
        except queue.Empty:
            return None

    def get_status(self) -> dict:
        return {
            "running": self._running,
            "port": self._port,
            "connected_clients": self._connected_clients,
            "queue_size": self.audio_queue.qsize(),
        }

    def get_url(self, pc_ip: str) -> str:
        return f"ws://{pc_ip}:{self._port}/audio"
