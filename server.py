"""Stdlib-only server for The Ferryman (Twilio Conversation Relay).

Routes:
  GET /health       -> {"ok": true}
  GET|POST /twiml   -> TwiML pointing Conversation Relay at ws(s)://host/ws
                       (Twilio voice webhooks default to POST)
  WS  /ws           -> Conversation Relay JSON frames <-> FerrymanSession

No third-party deps so it can run anywhere (Fly.io/Render/VPS) unchanged.
Honest scope: local skeleton, not yet deployed, no Twilio number attached.
"""
import base64
import hashlib
import json
import os
import struct
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from ferryman import FerrymanSession, relay_reply, twiml
from llm_layer import FerrymanLLM, openai_compatible

# Free-talk LLM colouring, only if the deploy environment supplies
# FERRYMAN_LLM_BASE_URL / _API_KEY / _MODEL. Unconfigured (the default)
# means complete=None and every unmatched turn uses the scripted line.
LLM = FerrymanLLM(openai_compatible())

WS_GUID = "258EAFA5-E914-47DA-95CA-C5AB0DC85B11"


def ws_accept(key: str) -> str:
    digest = hashlib.sha1((key + WS_GUID).encode()).digest()
    return base64.b64encode(digest).decode()


def encode_frame(payload: bytes, opcode: int = 0x1) -> bytes:
    header = bytearray([0x80 | opcode])  # FIN + opcode (1=text, 0xA=pong)
    n = len(payload)
    if n < 126:
        header.append(n)
    elif n < 65536:
        header.append(126)
        header += struct.pack(">H", n)
    else:
        header.append(127)
        header += struct.pack(">Q", n)
    return bytes(header) + payload


def read_frame(rfile):
    """Return (opcode, payload bytes) or (None, b'') on EOF."""
    head = rfile.read(2)
    if len(head) < 2:
        return None, b""
    opcode = head[0] & 0x0F
    masked = head[1] & 0x80
    length = head[1] & 0x7F
    if length == 126:
        length = struct.unpack(">H", rfile.read(2))[0]
    elif length == 127:
        length = struct.unpack(">Q", rfile.read(8))[0]
    mask = rfile.read(4) if masked else b""
    payload = rfile.read(length) if length else b""
    if masked:
        payload = bytes(b ^ mask[i % 4] for i, b in enumerate(payload))
    return opcode, payload


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args):  # keep logs clean; no caller data logged
        pass

    def do_POST(self):
        # Twilio voice webhook: form-encoded POST, body not needed.
        length = int(self.headers.get("Content-Length") or 0)
        if length:
            self.rfile.read(length)
        if self.path.split("?", 1)[0] == "/twiml":
            self._twiml()
        else:
            self.send_response(404)
            self.end_headers()

    def _twiml(self):
        host = self.headers.get("Host", "localhost")
        scheme = "wss" if self.headers.get("X-Forwarded-Proto") == "https" else "ws"
        body = twiml(f"{scheme}://{host}/ws").encode()
        self.send_response(200)
        self.send_header("Content-Type", "text/xml")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        path = self.path.split("?", 1)[0]
        if path == "/health":
            body = b'{"ok": true}'
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
        elif path == "/twiml":
            self._twiml()
        elif path == "/ws" and self.headers.get("Upgrade", "").lower() == "websocket":
            self._websocket()
        else:
            self.send_response(404)
            self.end_headers()

    def _websocket(self):
        key = self.headers.get("Sec-WebSocket-Key", "")
        self.send_response(101)
        self.send_header("Upgrade", "websocket")
        self.send_header("Connection", "Upgrade")
        self.send_header("Sec-WebSocket-Accept", ws_accept(key))
        self.end_headers()
        session = FerrymanSession(free_talk=LLM.reply)
        while True:
            opcode, payload = read_frame(self.rfile)
            if opcode is None or opcode == 0x8:  # EOF or close
                break
            if opcode == 0x9:  # ping -> pong
                self.wfile.write(encode_frame(payload, opcode=0xA))
                continue
            if opcode != 0x1:
                continue
            try:
                message = json.loads(payload.decode("utf-8"))
            except (ValueError, UnicodeDecodeError):
                continue
            for frame in relay_reply(session, message):
                self.wfile.write(encode_frame(json.dumps(frame).encode()))


if __name__ == "__main__":
    port = int(os.environ.get("PORT", "8080"))
    ThreadingHTTPServer(("0.0.0.0", port), Handler).serve_forever()
