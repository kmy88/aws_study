"""
shared/protocol.py
------------------
Mac <-> Windows 간 통신에 사용되는 이벤트 프로토콜 정의.
JSON 직렬화 기반 TCP 소켓 통신.
"""

import json
import struct
import socket
from enum import Enum


# ─────────────────────────────────────────────
# 이벤트 타입 정의
# ─────────────────────────────────────────────
class EventType(str, Enum):
    KEY_PRESS      = "key_press"
    KEY_RELEASE    = "key_release"
    MOUSE_MOVE     = "mouse_move"
    MOUSE_PRESS    = "mouse_press"
    MOUSE_RELEASE  = "mouse_release"
    MOUSE_SCROLL   = "mouse_scroll"
    MOUSE_CLICK    = "mouse_click"
    # 제어 메시지
    MODE_CHANGE    = "mode_change"
    HEARTBEAT      = "heartbeat"
    HANDSHAKE      = "handshake"
    ACK            = "ack"


# ─────────────────────────────────────────────
# 동작 모드 정의
# ─────────────────────────────────────────────
class OperationMode(str, Enum):
    HOST_ONLY   = "host_only"    # Mac 에서만 입력 처리 (로컬)
    CLIENT_ONLY = "client_only"  # 모든 입력을 Windows 로 전송
    MIRROR      = "mirror"       # 양쪽 모두에 입력 전달


DEFAULT_PORT      = 9999
PROTOCOL_VERSION  = "1.0"
HEADER_SIZE       = 4   # 메시지 길이를 담는 헤더 (4 bytes, big-endian uint32)


# ─────────────────────────────────────────────
# 이벤트 생성 헬퍼
# ─────────────────────────────────────────────
def make_key_event(event_type: str, key: str, modifiers: list = None) -> dict:
    return {
        "type": event_type,
        "key": key,
        "modifiers": modifiers or [],
    }


def make_mouse_move_event(x: int, y: int, dx: float = 0, dy: float = 0) -> dict:
    return {
        "type": EventType.MOUSE_MOVE,
        "x": x, "y": y,
        "dx": dx, "dy": dy,
    }


def make_mouse_button_event(event_type: str, x: int, y: int, button: str) -> dict:
    return {
        "type": event_type,
        "x": x, "y": y,
        "button": button,
    }


def make_scroll_event(x: int, y: int, dx: float, dy: float) -> dict:
    return {
        "type": EventType.MOUSE_SCROLL,
        "x": x, "y": y,
        "dx": dx, "dy": dy,
    }


def make_mode_event(mode: str) -> dict:
    return {"type": EventType.MODE_CHANGE, "mode": mode}


def make_heartbeat() -> dict:
    return {"type": EventType.HEARTBEAT}


def make_handshake(role: str) -> dict:
    return {
        "type": EventType.HANDSHAKE,
        "role": role,
        "version": PROTOCOL_VERSION,
    }


def make_ack(ok: bool = True, message: str = "") -> dict:
    return {"type": EventType.ACK, "ok": ok, "message": message}


# ─────────────────────────────────────────────
# 소켓 전송 / 수신 유틸
# ─────────────────────────────────────────────
def send_event(sock: socket.socket, event: dict) -> None:
    """딕셔너리 이벤트를 소켓으로 전송."""
    data = json.dumps(event, ensure_ascii=False).encode("utf-8")
    header = struct.pack(">I", len(data))
    sock.sendall(header + data)


def recv_event(sock: socket.socket) -> dict | None:
    """소켓에서 이벤트 딕셔너리 수신. 연결 끊김 시 None 반환."""
    header = _recv_exact(sock, HEADER_SIZE)
    if header is None:
        return None
    length = struct.unpack(">I", header)[0]
    payload = _recv_exact(sock, length)
    if payload is None:
        return None
    return json.loads(payload.decode("utf-8"))


def _recv_exact(sock: socket.socket, n: int) -> bytes | None:
    """정확히 n 바이트를 수신."""
    buf = b""
    while len(buf) < n:
        try:
            chunk = sock.recv(n - len(buf))
        except (ConnectionResetError, OSError):
            return None
        if not chunk:
            return None
        buf += chunk
    return buf
