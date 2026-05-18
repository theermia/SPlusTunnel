import asyncio
import struct
from protocol import lk_encode, make_sid
from settings import CHUNK_SIZE


class ServerRelay:
    def __init__(self, transport):
        self.transport = transport
        self.sessions = {}

    async def handle(self, msg):
        t = msg["t"]
        sid = msg["s"]

        if t == "C":
            await self._connect(sid, msg["h"], msg["p"])
        elif t == "D":
            sess = self.sessions.get(sid)
            if sess and sess.get("writer") and not sess["writer"].is_closing():
                sess["writer"].write(msg["data"])
        elif t == "X":
            sess = self.sessions.pop(sid, None)
            if sess and sess.get("writer"):
                sess["writer"].close()

    async def _connect(self, sid, host, port):
        try:
            reader, writer = await asyncio.wait_for(
                asyncio.open_connection(host, port), timeout=10
            )
        except Exception as e:
            print(f"[Relay] {sid[:8]} -> {host}:{port} FAIL: {e}")
            await self.transport.send(lk_encode({"t": "A", "s": sid, "ok": False}))
            return

        self.sessions[sid] = {"reader": reader, "writer": writer}
        print(f"[Relay] {sid[:8]} -> {host}:{port} OK")
        await self.transport.send(lk_encode({"t": "A", "s": sid, "ok": True}))
        asyncio.create_task(self._relay_loop(sid, reader))

    async def _relay_loop(self, sid, reader):
        try:
            while True:
                chunk = await reader.read(CHUNK_SIZE)
                if not chunk:
                    break
                await self.transport.send(lk_encode({"t": "D", "s": sid, "data": chunk}))
        except:
            pass
        finally:
            self.sessions.pop(sid, None)
            try:
                await self.transport.send(lk_encode({"t": "X", "s": sid}))
            except:
                pass


class ClientRelay:
    def __init__(self, transport):
        self.transport = transport
        self.sessions = {}

    async def handle(self, msg):
        t = msg["t"]
        sid = msg["s"]

        if t == "A":
            sess = self.sessions.get(sid)
            if not sess:
                return
            if msg["ok"]:
                sess["connected"] = True
                sess["socks_writer"].write(bytes([5, 0, 0, 1, 0, 0, 0, 0, 0, 0]))
                for chunk in sess.get("queue", []):
                    await self.transport.send(lk_encode({"t": "D", "s": sid, "data": chunk}))
                sess["queue"] = []
            else:
                sess["socks_writer"].write(bytes([5, 5, 0, 1, 0, 0, 0, 0, 0, 0]))
                sess["socks_writer"].close()
                self.sessions.pop(sid, None)
        elif t == "D":
            sess = self.sessions.get(sid)
            if sess and sess.get("socks_writer") and not sess["socks_writer"].is_closing():
                sess["socks_writer"].write(msg["data"])
        elif t == "X":
            sess = self.sessions.pop(sid, None)
            if sess and sess.get("socks_writer"):
                sess["socks_writer"].close()

    async def new_session(self, host, port, reader, writer):
        sid = make_sid()
        self.sessions[sid] = {
            "socks_writer": writer,
            "socks_reader": reader,
            "connected": False,
            "queue": [],
        }
        await self.transport.send(lk_encode({"t": "C", "s": sid, "h": host, "p": port}))
        asyncio.create_task(self._read_loop(sid, reader))

    async def _read_loop(self, sid, reader):
        try:
            while sid in self.sessions:
                chunk = await reader.read(CHUNK_SIZE)
                if not chunk:
                    break
                sess = self.sessions.get(sid)
                if not sess:
                    break
                if not sess["connected"]:
                    sess["queue"].append(chunk)
                else:
                    await self.transport.send(lk_encode({"t": "D", "s": sid, "data": chunk}))
        except:
            pass
        finally:
            self.sessions.pop(sid, None)
            try:
                await self.transport.send(lk_encode({"t": "X", "s": sid}))
            except:
                pass
