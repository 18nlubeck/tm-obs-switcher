"""Small OBS WebSocket (v5, built into OBS 28 and newer) client using only the Python standard library.

Only what the switcher needs: connect (with or without a password), list scenes, read and set the
program / preview scene, and check whether Studio Mode is on."""
import base64
import hashlib
import json
import os
import socket
import struct
import threading
import uuid


class OBSError(RuntimeError):
    pass


def auth_string(password, salt, challenge):
    secret = base64.b64encode(hashlib.sha256((password + salt).encode()).digest()).decode()
    return base64.b64encode(hashlib.sha256((secret + challenge).encode()).digest()).decode()


# ------------------------------------------------------------------ websocket framing (RFC 6455)
def send_frame(sock, payload, opcode=1, mask=True):
    data = payload.encode() if isinstance(payload, str) else payload
    head = bytes([0x80 | opcode])
    n = len(data)
    mbit = 0x80 if mask else 0
    if n < 126:
        head += bytes([mbit | n])
    elif n < 65536:
        head += bytes([mbit | 126]) + struct.pack(">H", n)
    else:
        head += bytes([mbit | 127]) + struct.pack(">Q", n)
    if mask:
        key = os.urandom(4)
        data = bytes(b ^ key[i % 4] for i, b in enumerate(data))
        head += key
    sock.sendall(head + data)


def _recv_exact(sock, n):
    buf = b""
    while len(buf) < n:
        chunk = sock.recv(n - len(buf))
        if not chunk:
            raise OBSError("OBS closed the connection")
        buf += chunk
    return buf


def recv_frame(sock):
    """(opcode, payload bytes) of one whole message (joins fragments)."""
    parts, first_op = [], None
    while True:
        b1, b2 = _recv_exact(sock, 2)
        fin, op = b1 & 0x80, b1 & 0x0F
        n = b2 & 0x7F
        if n == 126:
            n = struct.unpack(">H", _recv_exact(sock, 2))[0]
        elif n == 127:
            n = struct.unpack(">Q", _recv_exact(sock, 8))[0]
        key = _recv_exact(sock, 4) if b2 & 0x80 else None
        data = _recv_exact(sock, n)
        if key:
            data = bytes(b ^ key[i % 4] for i, b in enumerate(data))
        if op >= 8:                      # control frames can arrive between fragments
            return op, data
        if first_op is None:
            first_op = op
        parts.append(data)
        if fin:
            return first_op, b"".join(parts)


# ------------------------------------------------------------------ client
class _Leftover:
    """A socket that first hands back bytes already read past the HTTP handshake
    (OBS sends its Hello straight after the 101 answer, often in the same packet)."""

    def __init__(self, sock, extra):
        self.sock, self.extra = sock, extra

    def recv(self, n):
        if self.extra:
            out, self.extra = self.extra[:n], self.extra[n:]
            return out
        return self.sock.recv(n)

    def sendall(self, data):
        self.sock.sendall(data)

    def close(self):
        self.sock.close()


class OBSClient:
    def __init__(self, host="localhost", port=4455, password="", timeout=3.0):
        self.host, self.port, self.password, self.timeout = host, int(port), password or "", timeout
        self.sock = None
        self.lock = threading.Lock()
        self.version = None

    @property
    def connected(self):
        return self.sock is not None

    def connect(self):
        self.close()
        try:
            sock = socket.create_connection((self.host, self.port), timeout=self.timeout)
        except OSError as e:
            raise OBSError(f"Can't reach OBS at {self.host}:{self.port}. Is OBS open, with "
                           f"Tools > WebSocket Server Settings > Enable turned on? ({e})")
        try:
            key = base64.b64encode(os.urandom(16)).decode()
            host = f"[{self.host}]" if ":" in self.host else self.host
            sock.sendall((f"GET / HTTP/1.1\r\nHost: {host}:{self.port}\r\nUpgrade: websocket\r\n"
                          f"Connection: Upgrade\r\nSec-WebSocket-Key: {key}\r\nSec-WebSocket-Version: 13\r\n"
                          f"Sec-WebSocket-Protocol: obswebsocket.json\r\n\r\n").encode())
            head = b""
            while b"\r\n\r\n" not in head:
                chunk = sock.recv(1024)
                if not chunk:
                    raise OBSError("OBS closed the connection during the handshake")
                head += chunk
                if len(head) > 16384:
                    raise OBSError("Unexpected answer from OBS")
            status = head.split(b"\r\n", 1)[0]
            if b" 101 " not in status + b" ":
                raise OBSError(f"OBS refused the connection ({status.decode(errors='replace')})")
            expect = base64.b64encode(hashlib.sha1((key + "258EAFA5-E914-47DA-95CA-C5AB0DC85B11")
                                                   .encode()).digest()).decode()
            if expect.encode() not in head:
                raise OBSError("This doesn't look like the OBS WebSocket server")
            head, extra = head.split(b"\r\n\r\n", 1)
            sock = _Leftover(sock, extra)
            hello = self._recv_json(sock)
            if hello.get("op") != 0:
                raise OBSError("OBS did not say hello")
            d = hello.get("d", {})
            self.version = d.get("obsWebSocketVersion")
            ident = {"rpcVersion": 1, "eventSubscriptions": 0}
            if d.get("authentication"):
                if not self.password:
                    raise OBSError("OBS needs a password (Tools > WebSocket Server Settings > Show Connect Info)")
                a = d["authentication"]
                ident["authentication"] = auth_string(self.password, a["salt"], a["challenge"])
            send_frame(sock, json.dumps({"op": 1, "d": ident}))
            try:
                reply = self._recv_json(sock)
            except OBSError:
                raise OBSError("OBS rejected the password")
            if reply.get("op") != 2:
                raise OBSError("OBS did not accept the connection")
        except (OSError, ValueError) as e:
            sock.close()
            raise OBSError(f"Lost the connection to OBS: {e}")
        except OBSError:
            sock.close()
            raise
        self.sock = sock

    def _recv_json(self, sock):
        while True:
            op, data = recv_frame(sock)
            if op == 1:
                return json.loads(data.decode())
            if op == 9:
                send_frame(sock, data, opcode=10)
            elif op == 8:
                code = struct.unpack(">H", data[:2])[0] if len(data) >= 2 else 0
                if code == 4009:
                    raise OBSError("OBS rejected the password")
                raise OBSError(f"OBS closed the connection (code {code}) {data[2:].decode(errors='replace')}")

    def close(self):
        if self.sock:
            try:
                send_frame(self.sock, struct.pack(">H", 1000), opcode=8)
            except OSError:
                pass
            try:
                self.sock.close()
            except OSError:
                pass
        self.sock = None

    def request(self, request_type, data=None):
        with self.lock:
            if not self.sock:
                self.connect()
            rid = uuid.uuid4().hex
            msg = {"op": 6, "d": {"requestType": request_type, "requestId": rid}}
            if data:
                msg["d"]["requestData"] = data
            try:
                send_frame(self.sock, json.dumps(msg))
                while True:
                    reply = self._recv_json(self.sock)
                    if reply.get("op") == 7 and reply.get("d", {}).get("requestId") == rid:
                        break
            except (OSError, ValueError, OBSError) as e:
                self.close()
                raise OBSError(f"Lost the connection to OBS: {e}")
            d = reply["d"]
            status = d.get("requestStatus", {})
            if not status.get("result"):
                raise OBSError(f"OBS said no to {request_type}: {status.get('comment') or status.get('code')}")
            return d.get("responseData") or {}

    # --- what the switcher uses
    def scenes(self):
        data = self.request("GetSceneList")
        return [s.get("sceneName") for s in reversed(data.get("scenes", []))]     # OBS lists bottom-up

    def current_scene(self, preview=False):
        if preview:
            return self.request("GetCurrentPreviewScene").get("currentPreviewSceneName")
        return self.request("GetCurrentProgramScene").get("currentProgramSceneName")

    def studio_mode(self):
        return bool(self.request("GetStudioModeEnabled").get("studioModeEnabled"))

    def set_scene(self, name, preview=False):
        if preview:
            self.request("SetCurrentPreviewScene", {"sceneName": name})
        else:
            self.request("SetCurrentProgramScene", {"sceneName": name})
