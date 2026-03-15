"""
client/windows_client.py
------------------------
Windows 클라이언트 메인 프로그램.

역할
----
1. Mac 호스트(TCP 서버)에 연결
2. 수신한 이벤트를 pynput 으로 로컬에서 재현
3. 모드 변경 메시지를 수신하여 상태 업데이트
4. 연결 끊김 시 자동 재연결

실행 방법
---------
  # Mac 의 IP 를 환경변수로 설정 후 실행
  set KMS_HOST=192.168.0.100
  python -m client.windows_client

  # 또는 직접 실행
  python windows_client.py
"""

import sys, os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import socket
import time
import logging
import threading

from shared.protocol import (
    EventType, OperationMode,
    send_event, recv_event,
    make_handshake, make_heartbeat, make_ack,
)
from client.config import (
    HOST_IP, HOST_PORT,
    RECONNECT_DELAY, MAX_RECONNECT,
    RECV_TIMEOUT,
)
from client.event_player import play_event

# ─── 로깅 ──────────────────────────────────────────────────────────────────
logging.basicConfig(
    level=logging.INFO,
    format="[%(asctime)s] %(levelname)s %(message)s",
    datefmt="%H:%M:%S",
)
log = logging.getLogger("windows_client")


# ────────────────────────────────────────────────────────────────────────────
# WindowsClient
# ────────────────────────────────────────────────────────────────────────────
class WindowsClient:
    def __init__(self):
        self._mode      = OperationMode.CLIENT_ONLY
        self._running   = False
        self._sock      = None
        self._reconnect_count = 0

    # ──────────────────────────────────────────────
    # 공개 인터페이스
    # ──────────────────────────────────────────────
    def run(self):
        self._running = True
        log.info(f"Windows 클라이언트 시작")
        log.info(f"호스트: {HOST_IP}:{HOST_PORT}")

        while self._running:
            if MAX_RECONNECT and self._reconnect_count >= MAX_RECONNECT:
                log.error("최대 재연결 횟수 초과. 종료합니다.")
                break
            try:
                self._connect_and_loop()
            except KeyboardInterrupt:
                log.info("사용자 종료 요청")
                break
            except Exception as exc:
                log.error(f"예상치 못한 오류: {exc}")

            if self._running:
                log.info(f"{RECONNECT_DELAY}초 후 재연결 시도...")
                time.sleep(RECONNECT_DELAY)
                self._reconnect_count += 1

        log.info("Windows 클라이언트 종료")

    # ──────────────────────────────────────────────
    # 연결 및 이벤트 루프
    # ──────────────────────────────────────────────
    def _connect_and_loop(self):
        log.info(f"Mac 호스트에 연결 중... ({HOST_IP}:{HOST_PORT})")
        try:
            sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            sock.settimeout(10)
            sock.connect((HOST_IP, HOST_PORT))
        except (ConnectionRefusedError, socket.timeout, OSError) as exc:
            log.warning(f"연결 실패: {exc}")
            return

        self._sock = sock
        self._reconnect_count = 0
        log.info("연결 성공!")

        try:
            # 핸드셰이크
            send_event(sock, make_handshake(role="client"))
            ack = recv_event(sock)
            if not ack or not ack.get("ok"):
                log.error("핸드셰이크 거부됨")
                return
            log.info("핸드셰이크 완료")

            sock.settimeout(RECV_TIMEOUT)

            # heartbeat 전송 스레드
            hb_thread = threading.Thread(
                target=self._heartbeat_loop, daemon=True
            )
            hb_thread.start()

            # 메인 수신 루프
            self._recv_loop(sock)

        except Exception as exc:
            log.warning(f"세션 오류: {exc}")
        finally:
            try:
                sock.close()
            except Exception:
                pass
            self._sock = None
            log.info("연결 종료")

    def _recv_loop(self, sock: socket.socket):
        log.info("이벤트 수신 대기 중...")
        while self._running:
            event = recv_event(sock)
            if event is None:
                log.warning("서버 연결 끊김")
                break
            self._dispatch(event)

    def _dispatch(self, event: dict):
        etype = event.get("type")

        if etype == EventType.MODE_CHANGE:
            new_mode = event.get("mode", self._mode)
            log.info(f"모드 변경 수신: {self._mode} → {new_mode}")
            self._mode = new_mode
            return

        if etype == EventType.HEARTBEAT:
            # heartbeat 에 ACK 로 응답
            try:
                if self._sock:
                    send_event(self._sock, make_heartbeat())
            except Exception:
                pass
            return

        if etype == EventType.HANDSHAKE:
            return  # 핸드셰이크는 이미 처리됨

        # CLIENT_ONLY 또는 MIRROR 모드일 때만 실제 입력 재현
        if self._mode in (OperationMode.CLIENT_ONLY, OperationMode.MIRROR):
            play_event(event)
        else:
            log.debug(f"HOST_ONLY 모드 – 이벤트 무시: {etype}")

    # ──────────────────────────────────────────────
    # Heartbeat
    # ──────────────────────────────────────────────
    def _heartbeat_loop(self):
        while self._running and self._sock:
            time.sleep(10)
            try:
                if self._sock:
                    send_event(self._sock, make_heartbeat())
            except Exception:
                break


# ────────────────────────────────────────────────────────────────────────────
# 진입점
# ────────────────────────────────────────────────────────────────────────────
if __name__ == "__main__":
    # 대화형으로 호스트 IP 입력 받기
    if HOST_IP == "192.168.0.100":
        try:
            ip = input(f"Mac 호스트 IP 주소 입력 [{HOST_IP}]: ").strip()
            if ip:
                os.environ["KMS_HOST"] = ip
                # 설정 재로드
                import importlib, client.config as cfg_mod
                cfg_mod.HOST_IP = ip
                import client.windows_client as self_mod
                self_mod.HOST_IP = ip
        except (EOFError, KeyboardInterrupt):
            pass

    WindowsClient().run()
