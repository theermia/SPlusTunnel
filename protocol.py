import struct
import os


def make_sid():
    return os.urandom(6).hex()


def lk_encode(obj):
    t = obj["t"]
    sid = bytes.fromhex(obj["s"])
    if t == "C":
        host = obj["h"].encode()
        return b"C" + sid + struct.pack(">HB", obj["p"], len(host)) + host
    elif t == "A":
        return b"A" + sid + bytes([1 if obj.get("ok") else 0])
    elif t == "D":
        return b"D" + sid + obj["data"]
    elif t == "X":
        return b"X" + sid
    return b""


def lk_decode(buf):
    if len(buf) < 7:
        return None
    t = chr(buf[0])
    s = buf[1:7].hex()
    r = buf[7:]
    if t == "C":
        if len(r) < 3:
            return None
        port = struct.unpack(">H", r[0:2])[0]
        hl = r[2]
        return {"t": "C", "s": s, "h": r[3:3+hl].decode(), "p": port}
    elif t == "A":
        return {"t": "A", "s": s, "ok": len(r) > 0 and r[0] != 0}
    elif t == "D":
        return {"t": "D", "s": s, "data": r}
    elif t == "X":
        return {"t": "X", "s": s}
    return None
