"""
client/event_player.py
----------------------
Windows 에서 수신한 이벤트를 실제 키보드·마우스 입력으로 재현.
pynput 기반.
"""

import logging
from pynput.keyboard import Controller as KBCtrl, Key, KeyCode
from pynput.mouse    import Controller as MSCtrl, Button

from shared.protocol import EventType
from client.config   import MOUSE_SENSITIVITY

log = logging.getLogger("event_player")

_kb = KBCtrl()
_ms = MSCtrl()


# ─── 키 파싱 ────────────────────────────────────────────────────────────────
def _parse_key(key_str: str):
    """프로토콜 키 문자열 → pynput Key / KeyCode."""
    if key_str.startswith("<") and key_str.endswith(">"):
        name = key_str[1:-1]
        # 특수키 이름으로 시도
        try:
            return Key[name]
        except KeyError:
            pass
        # vk 코드로 시도
        try:
            return KeyCode(vk=int(name))
        except (ValueError, TypeError):
            pass
        return KeyCode.from_char(key_str)
    # 단일 문자
    return KeyCode.from_char(key_str)


# ─── 버튼 파싱 ──────────────────────────────────────────────────────────────
def _parse_button(btn_str: str) -> Button:
    try:
        return Button[btn_str]
    except KeyError:
        return Button.left


# ─── 메인 재현 함수 ─────────────────────────────────────────────────────────
def play_event(event: dict) -> None:
    """수신된 이벤트 딕셔너리를 로컬에서 재현."""
    etype = event.get("type")

    try:
        # ── 키보드 ──────────────────────────────────────────────────────────
        if etype == EventType.KEY_PRESS:
            key = _parse_key(event["key"])
            _kb.press(key)

        elif etype == EventType.KEY_RELEASE:
            key = _parse_key(event["key"])
            _kb.release(key)

        # ── 마우스 이동 ─────────────────────────────────────────────────────
        elif etype == EventType.MOUSE_MOVE:
            dx = event.get("dx", 0) * MOUSE_SENSITIVITY
            dy = event.get("dy", 0) * MOUSE_SENSITIVITY
            if dx or dy:
                _ms.move(int(dx), int(dy))

        # ── 마우스 버튼 ─────────────────────────────────────────────────────
        elif etype == EventType.MOUSE_PRESS:
            btn = _parse_button(event["button"])
            _ms.press(btn)

        elif etype == EventType.MOUSE_RELEASE:
            btn = _parse_button(event["button"])
            _ms.release(btn)

        # ── 마우스 스크롤 ───────────────────────────────────────────────────
        elif etype == EventType.MOUSE_SCROLL:
            dx = event.get("dx", 0)
            dy = event.get("dy", 0)
            _ms.scroll(dx, dy)

        # ── 클릭 (통합) ─────────────────────────────────────────────────────
        elif etype == EventType.MOUSE_CLICK:
            btn = _parse_button(event.get("button", "left"))
            x   = event.get("x", 0)
            y   = event.get("y", 0)
            _ms.position = (x, y)
            _ms.click(btn)

        else:
            log.debug(f"알 수 없는 이벤트 타입 무시: {etype}")

    except Exception as exc:
        log.warning(f"이벤트 재현 오류 [{etype}]: {exc}")
