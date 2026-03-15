"""
client/config.py
----------------
Windows 클라이언트 설정값 모음.
"""

import os
from shared.protocol import DEFAULT_PORT

# ─── 서버 연결 ─────────────────────────────────────────────────────────────
# Mac 호스트의 IP 주소.
# Bluetooth PAN 사용 시: Mac의 Bluetooth PAN IP (예: 169.254.x.x 또는 192.168.x.x)
# WiFi 사용 시: Mac의 WiFi IP 주소
HOST_IP         = os.environ.get("KMS_HOST", "192.168.0.100")  # ← Mac 의 IP로 수정
HOST_PORT       = int(os.environ.get("KMS_PORT", DEFAULT_PORT))

# ─── 재연결 ────────────────────────────────────────────────────────────────
RECONNECT_DELAY = 5       # 재연결 시도 간격 (초)
MAX_RECONNECT   = 0       # 0 = 무한 재시도

# ─── 입력 재현 ─────────────────────────────────────────────────────────────
MOUSE_SENSITIVITY = 1.0   # 마우스 이동 배율 (1.0 = 원본 그대로)

# ─── heartbeat ─────────────────────────────────────────────────────────────
RECV_TIMEOUT    = 30      # 소켓 수신 타임아웃 (초)
