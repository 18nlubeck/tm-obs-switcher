"""A pretend OBS WebSocket (v5) server, for the tests and for trying the app without OBS.

    python tests/fake_obs.py --port 4455 --password secret --scenes "Main Field,Field B,Rankings"

It prints every scene switch it receives."""
import argparse
import base64
import hashlib
import json
import os
import socketserver
import struct
import sys
import threading

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from obs_client import auth_string, recv_frame, send_frame  # noqa: E402

GUID = "258EAFA5-E914-47DA-95CA-C5AB0DC85B11"


class FakeOBS:
    def __init__(self, port=0, password="", scenes=("Scene",), studio=False, verbose=False):
        self.password = password
        self.scenes = list(scenes)
        self.program = self.scenes[0] if self.scenes else ""
        self.preview = self.program
        self.studio = studio
        self.verbose = verbose
        self.switches = []           # (kind, scene)
        outer = self

        class Handler(socketserver.BaseRequestHandler):
            def handle(self):
                outer._serve(self.request)

        class Srv(socketserver.ThreadingTCPServer):
            daemon_threads = True
            allow_reuse_address = True

        self.server = Srv(("127.0.0.1", port), Handler)
        self.port = self.server.server_address[1]

    def start(self):
        threading.Thread(target=self.server.serve_forever, daemon=True).start()
        return self

    def stop(self):
        self.server.shutdown()
        self.server.server_close()

    def _serve(self, sock):
        head = b""
        while b"\r\n\r\n" not in head:
            chunk = sock.recv(1024)
            if not chunk:
                return
            head += chunk
        key = next((ln.split(b":", 1)[1].strip().decode() for ln in head.split(b"\r\n")
                    if ln.lower().startswith(b"sec-websocket-key:")), "")
        accept = base64.b64encode(hashlib.sha1((key + GUID).encode()).digest()).decode()
        sock.sendall(("HTTP/1.1 101 Switching Protocols\r\nUpgrade: websocket\r\nConnection: Upgrade\r\n"
                      f"Sec-WebSocket-Accept: {accept}\r\nSec-WebSocket-Protocol: obswebsocket.json\r\n\r\n").encode())
        hello = {"obsWebSocketVersion": "5.5.0-fake", "rpcVersion": 1}
        salt, challenge = "c2FsdA==", base64.b64encode(os.urandom(8)).decode()
        if self.password:
            hello["authentication"] = {"challenge": challenge, "salt": salt}
        send_frame(sock, json.dumps({"op": 0, "d": hello}), mask=False)
        try:
            while True:
                op, data = recv_frame(sock)
                if op == 8:
                    return
                if op != 1:
                    continue
                msg = json.loads(data)
                if msg.get("op") == 1:
                    if self.password and msg["d"].get("authentication") != auth_string(self.password, salt, challenge):
                        send_frame(sock, struct.pack(">H", 4009) + b"Authentication failed.", opcode=8, mask=False)
                        return
                    send_frame(sock, json.dumps({"op": 2, "d": {"negotiatedRpcVersion": 1}}), mask=False)
                elif msg.get("op") == 6:
                    send_frame(sock, json.dumps({"op": 7, "d": self._answer(msg["d"])}), mask=False)
        except Exception:
            return

    def _answer(self, d):
        t, data = d.get("requestType"), d.get("requestData") or {}
        out = {"requestType": t, "requestId": d.get("requestId"), "requestStatus": {"result": True, "code": 100}}
        if t == "GetSceneList":
            out["responseData"] = {"currentProgramSceneName": self.program,
                                   "scenes": [{"sceneName": s, "sceneIndex": i}
                                              for i, s in enumerate(reversed(self.scenes))]}
        elif t == "GetCurrentProgramScene":
            out["responseData"] = {"currentProgramSceneName": self.program}
        elif t == "GetCurrentPreviewScene":
            out["responseData"] = {"currentPreviewSceneName": self.preview}
        elif t == "GetStudioModeEnabled":
            out["responseData"] = {"studioModeEnabled": self.studio}
        elif t in ("SetCurrentProgramScene", "SetCurrentPreviewScene"):
            name = data.get("sceneName")
            if name not in self.scenes:
                out["requestStatus"] = {"result": False, "code": 600, "comment": f"No source was found by the name of `{name}`."}
            elif t == "SetCurrentPreviewScene" and not self.studio:
                out["requestStatus"] = {"result": False, "code": 506, "comment": "Studio mode is not active."}
            else:
                if t == "SetCurrentProgramScene":
                    self.program = name
                else:
                    self.preview = name
                self.switches.append(("program" if t == "SetCurrentProgramScene" else "preview", name))
                if self.verbose:
                    print(f"OBS -> {self.switches[-1][0]}: {name}", flush=True)
        else:
            out["requestStatus"] = {"result": False, "code": 204, "comment": "Unknown request type"}
        return out


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--port", type=int, default=4455)
    ap.add_argument("--password", default="")
    ap.add_argument("--studio", action="store_true")
    ap.add_argument("--scenes", default="Field A,Field B,Field C,Field D,Rankings,Logo")
    a = ap.parse_args()
    obs = FakeOBS(a.port, a.password, [s.strip() for s in a.scenes.split(",") if s.strip()], a.studio, True).start()
    print(f"Fake OBS listening on 127.0.0.1:{obs.port} (Ctrl+C to stop)")
    try:
        threading.Event().wait()
    except KeyboardInterrupt:
        obs.stop()
