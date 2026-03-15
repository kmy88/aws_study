"""
host/config.py
--------------
Mac 호스트 설정값 모음.
"""

import os
from shared.protocol import OperationMode, DEFAULT_PORT

# ─── 네트워크 ───────────────────────────────
HOST_BIND_ADDR  = "0.0.0.0"          # 모든 인터페이스에서 수신 (Bluetooth PAN 포함)
HOST_PORT       = int(os.environ.get("KMS_PORT", DEFAULT_PORT))

# ─── 동작 모드 ──────────────────────────────
INITIAL_MODE    = OperationMode.CLIENT_ONLY   # 시작 시 기본 모드

# ─── 단축키 (모드 전환) ─────────────────────
#   Scroll Lock 키가 없는 Mac 키보드 → F13 사용
#   HOST_ONLY   : Ctrl + Alt + 1
#   CLIENT_ONLY : Ctrl + Alt + 2
#   MIRROR      : Ctrl + Alt + 3
MODE_HOTKEYS = {
    "<ctrl>+<alt>+1": OperationMode.HOST_ONLY,
    "<ctrl>+<alt>+2": OperationMode.CLIENT_ONLY,
    "<ctrl>+<alt>+3": OperationMode.MIRROR,
}

# ─── 마우스 ─────────────────────────────────
MOUSE_MOVE_RELATIVE = True    # True: 상대 이동량 전송 / False: 절대 좌표 전송

# ─── 연결 ────────────────────────────────────
MAX_CLIENTS     = 1           # 동시 연결 허용 클라이언트 수
HEARTBEAT_SEC   = 5           # heartbeat 전송 간격 (초)
RECV_TIMEOUT    = 30          # 소켓 수신 타임아웃 (초)
