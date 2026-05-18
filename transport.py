import asyncio
import os
import ssl

os.environ["LIVEKIT_INSECURE_SKIP_VERIFY"] = "1"
ssl._create_default_https_context = ssl._create_unverified_context
try:
    import certifi
    os.environ["SSL_CERT_FILE"] = certifi.where()
    os.environ["SSL_CERT_DIR"] = ""
except ImportError:
    pass

from livekit import rtc as livekit_rtc
from livekit.rtc import DataPacketKind
from protocol import lk_decode
from settings import LK_URL


class LiveKitTransport:
    def __init__(self, token, on_message=None):
        self.token = token
        self.on_message = on_message
        self.room = None
        self._rx = 0
        self._tx = 0
        self._queue = asyncio.Queue()
        self._sender_task = None

    async def connect(self):
        room = livekit_rtc.Room()

        @room.on("data_received")
        def on_data(packet, *args, **kwargs):
            raw = packet.data if hasattr(packet, "data") else packet
            self._rx += len(raw)
            msg = lk_decode(raw)
            if msg and self.on_message:
                asyncio.create_task(self.on_message(msg))

        @room.on("disconnected")
        def on_disc(*args, **kwargs):
            print("[Transport] Disconnected")

        @room.on("participant_connected")
        def on_join(*args, **kwargs):
            print("[Transport] Peer joined")

        @room.on("participant_disconnected")
        def on_leave(*args, **kwargs):
            print("[Transport] Peer left")

        await room.connect(LK_URL, self.token)
        self.room = room
        self._sender_task = asyncio.create_task(self._send_loop())
        print(f"[Transport] Connected to {LK_URL}")

    async def _send_loop(self):
        while self.room:
            data = await self._queue.get()
            if data is None:
                break
            try:
                await self.room.local_participant.publish_data(data, kind=DataPacketKind.KIND_RELIABLE)
            except Exception:
                await asyncio.sleep(0.5)

    async def send(self, data):
        if self.room:
            self._tx += len(data)
            await self._queue.put(data)

    async def close(self):
        if self._sender_task:
            await self._queue.put(None)
            self._sender_task = None
        if self.room:
            await self.room.disconnect()
            self.room = None
