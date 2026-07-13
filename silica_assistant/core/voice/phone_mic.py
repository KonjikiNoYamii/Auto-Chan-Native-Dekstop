"""
PhoneMic Manager

Manages the WebSocket server that receives audio from the Android PhoneMic app.
Provides audio chunks to the voice system via thread-safe queue.Queue.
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
        self._server_error: Optional[str] = None

    @property
    def is_running(self) -> bool:
        # Check both flag AND thread liveness
        if not self._running:
            return False
        if self._server_thread and not self._server_thread.is_alive():
            self._running = False
            return False
        return True

    @property
    def last_error(self) -> Optional[str]:
        return self._server_error

    @property
    def port(self) -> int:
        return self._port

    def start(self, port: int = 8765, host: str = "0.0.0.0") -> bool:
        if self.is_running:
            logger.warning("PhoneMic server already running")
            return False

        self._port = port
        self._host = host
        self._server_error = None

        try:
            self._server_thread = threading.Thread(
                target=self._run_server, daemon=True, name="PhoneMic-Server"
            )
            self._server_thread.start()
            self._running = True

            # Wait briefly to check if server started OK
            self._server_thread.join(timeout=2.0)
            if self._server_thread.is_alive():
                logger.info(f"PhoneMic server started on {host}:{port}")
                return True
            else:
                # Thread died immediately
                self._running = False
                logger.error(f"PhoneMic server thread died: {self._server_error}")
                return False

        except Exception as e:
            self._running = False
            self._server_error = str(e)
            logger.error(f"Failed to start PhoneMic server: {e}")
            return False

    def _run_server(self):
        import asyncio

        try:
            import websockets
        except ImportError as e:
            self._server_error = "websockets module not installed: pip install websockets"
            logger.error(self._server_error)
            return

        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)

        async def handler(websocket):
            self._connected_clients += 1
            logger.info(f"Android client connected (total: {self._connected_clients})")

            try:
                async for message in websocket:
                    if isinstance(message, bytes):
                        try:
                            self.audio_queue.put_nowait(message)
                        except queue.Full:
                            try:
                                self.audio_queue.get_nowait()
                            except queue.Empty:
                                pass
                            self.audio_queue.put_nowait(message)
            except websockets.exceptions.ConnectionClosed:
                pass
            except Exception as e:
                logger.error(f"Handler error: {e}")
            finally:
                self._connected_clients -= 1
                logger.info(f"Android client disconnected (total: {self._connected_clients})")

        async def run():
            try:
                server = await websockets.serve(handler, self._host, self._port)
                logger.info(f"PhoneMic WebSocket server running on ws://{self._host}:{self._port}")
                await asyncio.Future()
            except OSError as e:
                self._server_error = f"Port {self._port} already in use or unavailable"
                logger.error(self._server_error)
            except Exception as e:
                self._server_error = str(e)
                logger.error(f"Server error: {e}")

        try:
            loop.run_until_complete(run())
        except Exception as e:
            self._server_error = str(e)
            logger.error(f"PhoneMic server fatal error: {e}")
        finally:
            loop.close()

    def stop(self):
        if not self._running:
            return
        self._running = False
        self._connected_clients = 0
        logger.info("PhoneMic server stopped")

    def get_audio_chunk(self, timeout: float = 0.5) -> Optional[bytes]:
        try:
            return self.audio_queue.get(timeout=timeout)
        except queue.Empty:
            return None

    def get_status(self) -> dict:
        return {
            "running": self.is_running,
            "port": self._port,
            "connected_clients": self._connected_clients,
            "queue_size": self.audio_queue.qsize(),
            "error": self._server_error,
        }

    def get_url(self, pc_ip: str) -> str:
        return f"http://{pc_ip}:{self._port}/"
