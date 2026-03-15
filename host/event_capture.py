"""
host/event_capture.py
---------------------
Mac에서 키보드·마우스 이벤트를 캡처하고 콜백으로 전달.
pynput 기반.
"""

import threading
from pynput import keyboard, mouse
from pynput.keyboard import Key, KeyCode
from shared.protocol import (
    EventType,
    make_key_event,
    make_mouse_move_event,
    make_mouse_button_event,
    make_scroll_event,
)

# 수식키(modifier) 추적용 집합
_active_modifiers: set = set()

_MODIFIER_KEYS = {
    Key.shift, Key.shift_l, Key.shift_r,
    Key.ctrl,  Key.ctrl_l,  Key.ctrl_r,
    Key.alt,   Key.alt_l,   Key.alt_r,
    Key.cmd,   Key.cmd_l,   Key.cmd_r,
}


def _key_to_str(key) -> str:
    """pynput Key/KeyCode → 문자열 변환."""
    if isinstance(key, KeyCode):
        return key.char if key.char else f"<{key.vk}>"
    return f"<{key.name}>"


def _get_modifiers() -> list:
    return [_key_to_str(m) for m in _active_modifiers]


class EventCapture:
    """
    키보드·마우스 이벤트를 캡처해 on_event(dict) 콜백으로 전달.

    Parameters
    ----------
    on_event : callable
        이벤트 딕셔너리를 받는 콜백 함수.
    on_hotkey : callable
        (hotkey_str, new_mode) 를 받는 모드 전환 콜백.
    mode_hotkeys : dict
        {"<ctrl>+<alt>+1": OperationMode.HOST_ONLY, ...}
    capture_mouse_relative : bool
        True 이면 마우스 이동을 상대값(dx, dy)으로 전송.
    """

    def __init__(
        self,
        on_event,
        on_hotkey=None,
        mode_hotkeys: dict = None,
        capture_mouse_relative: bool = True,
    ):
        self._on_event = on_event
        self._on_hotkey = on_hotkey
        self._mode_hotkeys = mode_hotkeys or {}
        self._relative = capture_mouse_relative

        self._prev_x: float | None = None
        self._prev_y: float | None = None
        self._lock = threading.Lock()

        self._kb_listener  = None
        self._ms_listener  = None

    # ──────────────────────────────────────────────
    # 공개 메서드
    # ──────────────────────────────────────────────
    def start(self):
        self._kb_listener = keyboard.Listener(
            on_press=self._on_key_press,
            on_release=self._on_key_release,
        )
        self._ms_listener = mouse.Listener(
            on_move=self._on_mouse_move,
            on_click=self._on_mouse_click,
            on_scroll=self._on_mouse_scroll,
        )
        self._kb_listener.start()
        self._ms_listener.start()

    def stop(self):
        if self._kb_listener:
            self._kb_listener.stop()
        if self._ms_listener:
            self._ms_listener.stop()

    def join(self):
        if self._kb_listener:
            self._kb_listener.join()
        if self._ms_listener:
            self._ms_listener.join()

    # ──────────────────────────────────────────────
    # 키보드 핸들러
    # ──────────────────────────────────────────────
    def _on_key_press(self, key):
        if key in _MODIFIER_KEYS:
            _active_modifiers.add(key)

        # 단축키 감지
        combo = self._detect_hotkey()
        if combo and self._on_hotkey:
            mode = self._mode_hotkeys[combo]
            self._on_hotkey(combo, mode)
            return  # 모드 전환 키는 원격으로 전송하지 않음

        event = make_key_event(EventType.KEY_PRESS, _key_to_str(key), _get_modifiers())
        self._emit(event)

    def _on_key_release(self, key):
        event = make_key_event(EventType.KEY_RELEASE, _key_to_str(key), _get_modifiers())
        self._emit(event)
        _active_modifiers.discard(key)

    def _detect_hotkey(self) -> str | None:
        """현재 누른 수식키 조합이 등록된 단축키인지 확인."""
        for combo in self._mode_hotkeys:
            parts = combo.split("+")
            # 마지막 파트가 실제 트리거 키, 앞은 수식키
            trigger = parts[-1]
            mods    = parts[:-1]
            mod_strs = [_key_to_str(m) for m in _active_modifiers]
            if all(m in mod_strs for m in mods):
                # trigger 확인은 key_press 이벤트에서 이미 호출되었으므로
                # 호출 시점에 trigger 가 수식키 집합에 없는 경우만 체크
                # → 간단 구현: 수식키만 맞으면 OK (단순 트리거 감지)
                return combo
        return None

    # ──────────────────────────────────────────────
    # 마우스 핸들러
    # ──────────────────────────────────────────────
    def _on_mouse_move(self, x, y):
        with self._lock:
            if self._relative:
                dx = (x - self._prev_x) if self._prev_x is not None else 0
                dy = (y - self._prev_y) if self._prev_y is not None else 0
                self._prev_x, self._prev_y = x, y
                event = make_mouse_move_event(x, y, dx, dy)
            else:
                self._prev_x, self._prev_y = x, y
                event = make_mouse_move_event(x, y)
        self._emit(event)

    def _on_mouse_click(self, x, y, button, pressed):
        btn_name = button.name  # 'left' | 'right' | 'middle'
        etype = EventType.MOUSE_PRESS if pressed else EventType.MOUSE_RELEASE
        event = make_mouse_button_event(etype, x, y, btn_name)
        self._emit(event)

    def _on_mouse_scroll(self, x, y, dx, dy):
        event = make_scroll_event(x, y, dx, dy)
        self._emit(event)

    # ──────────────────────────────────────────────
    # 내부
    # ──────────────────────────────────────────────
    def _emit(self, event: dict):
        try:
            self._on_event(event)
        except Exception as exc:
            print(f"[EventCapture] 콜백 오류: {exc}")
