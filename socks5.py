import asyncio
import struct
from settings import SOCKS5_HOST, SOCKS5_PORT


class Socks5Server:
    def __init__(self, relay):
        self.relay = relay
        self._server = None

    async def start(self, host=SOCKS5_HOST, port=SOCKS5_PORT):
        self._server = await asyncio.start_server(self._handle, host, port)
        print(f"[SOCKS5] Listening on {host}:{port}")

    async def _handle(self, reader, writer):
        try:
            greeting = await reader.read(256)
            if not greeting or greeting[0] != 5:
                writer.close()
                return
            writer.write(bytes([5, 0]))
            await writer.drain()

            req = await reader.read(512)
            if not req or req[0] != 5 or req[1] != 1:
                writer.write(bytes([5, 7, 0, 1, 0, 0, 0, 0, 0, 0]))
                writer.close()
                return

            atyp = req[3]
            if atyp == 1:
                host = f"{req[4]}.{req[5]}.{req[6]}.{req[7]}"
                port = struct.unpack(">H", req[8:10])[0]
            elif atyp == 3:
                hl = req[4]
                host = req[5:5+hl].decode()
                port = struct.unpack(">H", req[5+hl:7+hl])[0]
            elif atyp == 4:
                writer.write(bytes([5, 8, 0, 1, 0, 0, 0, 0, 0, 0]))
                writer.close()
                return
            else:
                writer.write(bytes([5, 8, 0, 1, 0, 0, 0, 0, 0, 0]))
                writer.close()
                return

            await self.relay.new_session(host, port, reader, writer)

        except Exception:
            writer.close()
