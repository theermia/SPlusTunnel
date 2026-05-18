import asyncio
import sys
from settings import SOCKS5_PORT
from transport import LiveKitTransport
from relay import ServerRelay, ClientRelay
from socks5 import Socks5Server


async def run_server(token):
    relay = ServerRelay(None)
    transport = LiveKitTransport(token, on_message=relay.handle)
    relay.transport = transport
    await transport.connect()
    print("[Server] Ready - waiting for client connections")
    try:
        await asyncio.Event().wait()
    except (KeyboardInterrupt, asyncio.CancelledError):
        pass
    await transport.close()


async def run_client(token, port):
    relay = ClientRelay(None)
    transport = LiveKitTransport(token, on_message=relay.handle)
    relay.transport = transport
    await transport.connect()
    socks = Socks5Server(relay)
    await socks.start(port=port)
    print(f"[Client] Ready - SOCKS5 proxy on 127.0.0.1:{port}")
    try:
        await asyncio.Event().wait()
    except (KeyboardInterrupt, asyncio.CancelledError):
        pass
    await transport.close()


def main():
    if len(sys.argv) < 2 or sys.argv[1] not in ("server", "client"):
        print("SoroushPlus Tunnel")
        print()
        print("Usage:")
        print("  python app.py server          Run on machine with free internet")
        print("  python app.py client [port]   Run on restricted machine")
        print()
        print("Both sides need a LiveKit token from SoroushPlus web call.")
        print("Get it from DevTools -> Network -> WS -> k.splus.ir connection URL.")
        sys.exit(1)

    mode = sys.argv[1]
    port = int(sys.argv[2]) if len(sys.argv) > 2 else SOCKS5_PORT
    token = input("Paste access_token: ").strip()
    if not token:
        print("No token.")
        sys.exit(1)

    if mode == "server":
        asyncio.run(run_server(token))
    else:
        asyncio.run(run_client(token, port))


if __name__ == "__main__":
    main()
