"""
host/mac_host.py
----------------
Mac 호스트 메인 프로그램.

역할
----
1. TCP 서버로 Windows 클라이언트 연결 수신
2. 키보드·마우스 이벤트를 캡처
3. 현재 동작 모드에 따라 이벤트를 로컬 실행 / 원격 전송 / 양쪽 동시 처리

동작 모드 (단축키로 실시간 전환)
---------------------------------
Ctrl+Alt+1 → HOST_ONLY   : Mac 에서만 입력 처리 (원격 전송 없음)
Ctrl+Alt+2 → CLIENT_ONLY : 모든 입력을 Windows 로 전송
Ctrl+Alt+3 → MIRROR      : 양쪽 모두 동일한 입력 처리

실행 방법
---------
  cd <project_root>
  python -m host.mac_host

  # 포트 변경
  KMS_PORT=8888 python -m host.mac_host
"""

import sys
import socket
import threading
import time
import logging

# shared, host 패키지를 임포트하기 위해 프로젝트 루트를 경로에 추가
import os; sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from shared.protocol import (
    EventType, OperationMode,
    send_event, recv_event,
    make_handshake, make_ack, make_heartbeat, make_mode_event,
)
from host.config import (
    HOST_BIND_ADDR, HOST_PORT, INITIAL_MODE,
    MODE_HOTKEYS, MOUSE_MOVE_RELATIVE,
    MAX_CLIENTS, HEARTBEAT_SEC, RECV_TIMEOUT,
)
from host.event_capture import EventCapture

# ─── 로깅 설정 ──────────────────────────────────────────────────────────────
logging.basicConfig(
    level=logging.INFO,
    format="[%(asctime)s] %(levelname)s %(message)s",
    datefmt="%H:%M:%S",
)
log = logging.getLogger("mac_host")

# ─── 로컬 입력 재현 (MIRROR / HOST_ONLY 모드용) ─────────────────────────────
try:
    from pynput.keyboard import Controller as KBCtrl, Key, KeyCode
    from pynput.mouse import Controller as MSCtrl, Button
    _local_kb = KBCtrl()
    _local_ms = MSCtrl()
    _LOCAL_AVAILABLE = True
except Exception:
    _LOCAL_AVAILABLE = False
    log.warning("pynput Controller 초기화 실패 – 로컬 재현 비활성화")


def _play_local(event: dict):
    """이벤트를 Mac 로컬에서 재현."""
    if not _LOCAL_AVAILABLE:
        return
    try:
        etype = event.get("type")
        if etype == EventType.KEY_PRESS:
            key = _parse_key(event["key"])
            _local_kb.press(key)
        elif etype == EventType.KEY_RELEASE:
            key = _parse_key(event["key"])
            _local_kb.release(key)
        elif etype == EventType.MOUSE_MOVE:
            _local_ms.move(int(event["dx"]), int(event["dy"]))
        elif etype in (EventType.MOUSE_PRESS, EventType.MOUSE_RELEASE):
            btn = _parse_button(event["button"])
            if etype == EventType.MOUSE_PRESS:
                _local_ms.press(btn)
            else:
                _local_ms.release(btn)
        elif etype == EventType.MOUSE_SCROLL:
            _local_ms.scroll(event["dx"], event["dy"])
    except Exception as exc:
        log.debug(f"로컬 재현 오류: {exc}")


def _parse_key(key_str: str):
    if key_str.startswith("<") and key_str.endswith(">"):
        name = key_str[1:-1]
        try:
            return Key[name]
        except KeyError:
            try:
                return KeyCode(vk=int(name))
            except (ValueError, TypeError):
                return KeyCode.from_char(key_str)
    return KeyCode.from_char(key_str)


def _parse_button(btn_str: str):
    try:
        return Button[btn_str]
    except KeyError:
        return Button.left


# ────────────────────────────────────────────────────────────────────────────
# MacHost
# ────────────────────────────────────────────────────────────────────────────
class MacHost:
    def __init__(self):
        self._mode          = INITIAL_MODE
        self._mode_lock     = threading.Lock()
        self._client_sock   = None      # 연결된 Windows 클라이언트 소켓
        self._client_lock   = threading.Lock()
        self._running       = False
        self._capture       = None

    # ──────────────────────────────────────────────
    # 공개 인터페이스
    # ──────────────────────────────────────────────
    def run(self):
        self._running = True
        log.info(f"Mac 호스트 시작 | 초기 모드: {self._mode}")
        log.info(f"바인드 주소: {HOST_BIND_ADDR}:{HOST_PORT}")
        log.info("단축키: Ctrl+Alt+1=HOST_ONLY | Ctrl+Alt+2=CLIENT_ONLY | Ctrl+Alt+3=MIRROR")

        # 이벤트 캡처 시작
        self._capture = EventCapture(
            on_event=self._on_event,
            on_hotkey=self._on_hotkey,
            mode_hotkeys=MODE_HOTKEYS,
            capture_mouse_relative=MOUSE_MOVE_RELATIVE,
        )
        self._capture.start()

        # TCP 서버 스레드 시작
        server_thread = threading.Thread(target=self._serve, daemon=True)
        server_thread.start()

        log.info("이벤트 캡처 중... Ctrl+C 로 종료")
        try:
            self._capture.join()
        except KeyboardInterrupt:
            log.info("종료 요청")
        finally:
            self._shutdown()

    # ──────────────────────────────────────────────
    # 이벤트 처리
    # ──────────────────────────────────────────────
    def _on_event(self, event: dict):
        with self._mode_lock:
            mode = self._mode

        if mode == OperationMode.HOST_ONLY:
            _play_local(event)

        elif mode == OperationMode.CLIENT_ONLY:
            self._send_to_client(event)

        elif mode == OperationMode.MIRROR:
            _play_local(event)
            self._send_to_client(event)

    def _on_hotkey(self, combo: str, new_mode: str):
        with self._mode_lock:
            old_mode = self._mode
            self._mode = new_mode
        log.info(f"모드 전환: {old_mode} → {new_mode}  ({combo})")
        # 클라이언트에게 모드 변경 알림
        self._send_to_client(make_mode_event(new_mode))

    # ──────────────────────────────────────────────
    # 클라이언트 전송
    # ──────────────────────────────────────────────
    def _send_to_client(self, event: dict):
        with self._client_lock:
            sock = self._client_sock
        if sock is None:
            return
        try:
            send_event(sock, event)
        except (BrokenPipeError, OSError) as exc:
            log.warning(f"클라이언트 전송 오류 – 연결 해제: {exc}")
            self._drop_client()

    def _drop_client(self):
        with self._client_lock:
            if self._client_sock:
                try:
                    self._client_sock.close()
                except Exception:
                    pass
                self._client_sock = None
        log.info("클라이언트 연결 해제됨")

    # ──────────────────────────────────────────────
    # TCP 서버
    # ──────────────────────────────────────────────
    def _serve(self):
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as srv:
            srv.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            srv.bind((HOST_BIND_ADDR, HOST_PORT))
            srv.listen(MAX_CLIENTS)
            log.info(f"클라이언트 연결 대기 중... ({HOST_BIND_ADDR}:{HOST_PORT})")

            while self._running:
                try:
                    srv.settimeout(1.0)
                    conn, addr = srv.accept()
                except socket.timeout:
                    continue
                except OSError:
                    break
                log.info(f"클라이언트 연결: {addr}")
                threading.Thread(
                    target=self._handle_client,
                    args=(conn, addr),
                    daemon=True,
                ).start()

    def _handle_client(self, conn: socket.socket, addr):
        conn.settimeout(RECV_TIMEOUT)
        try:
            # 핸드셰이크
            hello = recv_event(conn)
            if not hello or hello.get("type") != EventType.HANDSHAKE:
                log.warning(f"{addr}: 핸드셰이크 실패")
                conn.close()
                return

            send_event(conn, make_ack(ok=True, message="연결 승인"))
            log.info(f"{addr}: 핸드셰이크 완료 (role={hello.get('role')})")

            with self._client_lock:
                if self._client_sock:
                    self._client_sock.close()
                self._client_sock = conn

            # 현재 모드를 클라이언트에게 전송
            with self._mode_lock:
                mode = self._mode
            send_event(conn, make_mode_event(mode))

            # heartbeat 스레드
            hb_thread = threading.Thread(
                target=self._heartbeat_loop, args=(conn,), daemon=True
            )
            hb_thread.start()

            # 클라이언트로부터 수신 루프 (ACK 등)
            while self._running:
                evt = recv_event(conn)
                if evt is None:
                    break
                if evt.get("type") == EventType.HEARTBEAT:
                    pass  # 클라이언트 heartbeat 수신
                elif evt.get("type") == EventType.ACK:
                    log.debug(f"ACK 수신: {evt}")

        except Exception as exc:
            log.warning(f"{addr}: 연결 오류 – {exc}")
        finally:
            self._drop_client()
            log.info(f"{addr}: 세션 종료")

    def _heartbeat_loop(self, conn: socket.socket):
        while self._running:
            time.sleep(HEARTBEAT_SEC)
            try:
                send_event(conn, make_heartbeat())
            except Exception:
                break

    # ──────────────────────────────────────────────
    # 정리
    # ──────────────────────────────────────────────
    def _shutdown(self):
        self._running = False
        if self._capture:
            self._capture.stop()
        self._drop_client()
        log.info("Mac 호스트 종료")


# ────────────────────────────────────────────────────────────────────────────
# 진입점
# ────────────────────────────────────────────────────────────────────────────
if __name__ == "__main__":
    MacHost().run()
