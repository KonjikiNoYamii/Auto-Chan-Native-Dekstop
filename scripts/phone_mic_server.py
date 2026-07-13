#!/usr/bin/env python3
"""
PhoneMic WebSocket Server

Receives raw PCM audio (16kHz mono) from the Android PhoneMic app
and feeds it into the voice system.

Usage:
    python phone_mic_server.py [--port 8765] [--host 0.0.0.0]
"""

import asyncio
import argparse
import logging
import queue
import sys

try:
    import websockets
except ImportError:
    print("Install websockets: pip install websockets")
    sys.exit(1)

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
logger = logging.getLogger("phone_mic")

# Global audio queue for voice system integration
audio_queue: asyncio.Queue = asyncio.Queue()
connected_clients = set()
server_instance = None


async def handler(websocket):
    """Handle incoming WebSocket connection from Android app."""
    client_id = id(websocket)
    connected_clients.add(websocket)
    logger.info(f"Client connected: {client_id} (total: {len(connected_clients)})")

    try:
        async for message in websocket:
            if isinstance(message, bytes):
                # Raw PCM data: 16kHz mono 16-bit
                await audio_queue.put(message)
            else:
                # Text commands (JSON)
                logger.debug(f"Text message: {message}")
    except websockets.exceptions.ConnectionClosed:
        pass
    finally:
        connected_clients.discard(websocket)
        logger.info(f"Client disconnected: {client_id} (total: {len(connected_clients)})")


async def get_audio_chunk(timeout: float = 0.5):
    """Get next audio chunk from the queue. Used by voice system."""
    try:
        return await asyncio.wait_for(audio_queue.get(), timeout=timeout)
    except asyncio.TimeoutError:
        return None


def is_client_connected():
    """Check if any Android client is connected."""
    return len(connected_clients) > 0


async def main(host: str, port: int):
    global server_instance

    logger.info(f"PhoneMic server starting on {host}:{port}")
    logger.info(f"Connect Android app to: ws://<PC-IP>:{port}/audio")

    async with websockets.serve(handler, host, port):
        logger.info(f"Server running on ws://{host}:{port}")
        await asyncio.Future()  # Run forever


def run_server(host: str = "0.0.0.0", port: int = 8765):
    """Run the WebSocket server."""
    asyncio.run(main(host, port))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="PhoneMic WebSocket Server")
    parser.add_argument("--host", default="0.0.0.0", help="Bind host (default: 0.0.0.0)")
    parser.add_argument("--port", type=int, default=8765, help="Bind port (default: 8765)")
    args = parser.parse_args()

    run_server(args.host, args.port)
