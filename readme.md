##AWS Dynamo DB Connection Configuration ##


AWS Console -> IAM -> Access Management ->Users-> Add User
![image](https://github.com/kmy88/aws_study/assets/61284246/959b49df-035a-4142-9820-cf81c8378828)


역활->역활추가

![image](https://github.com/kmy88/aws_study/assets/61284246/a8ca2bb7-b8f4-40ae-b7c0-9a98375e2740)



![image](https://github.com/kmy88/aws_study/assets/61284246/8d448c9f-4448-4523-99cf-13efbc8f88e7)


![image](https://github.com/kmy88/aws_study/assets/61284246/3b5ad1ee-4134-4608-b7d2-f8a16d33b816)


역활 생성후 사용자->사용자그룹-> 권한추가

---

# Bluetooth Keyboard & Mouse Sync

Mac M1 Pro 내장 블루투스(또는 Wi-Fi)를 이용해 Mac 의 키보드·마우스 입력을
Windows 11 PC 로 전달하는 호스트/클라이언트 소프트웨어입니다.
**별도 하드웨어 없이** Python + pynput 만으로 동작합니다.

---

## 아키텍처

```
┌──────────────────────────────────────────────────────────────┐
│                        Mac (Host)                            │
│                                                              │
│  ┌────────────┐    ┌──────────────┐    ┌──────────────────┐ │
│  │  Keyboard  │    │    Mouse     │    │  Mode Hotkeys    │ │
│  │  Listener  │    │  Listener    │    │  Ctrl+Alt+1/2/3  │ │
│  └─────┬──────┘    └──────┬───────┘    └────────┬─────────┘ │
│        └──────────────────┴──────────────────────┘          │
│                           │                                  │
│                    ┌──────▼──────┐                           │
│                    │ EventCapture│                           │
│                    └──────┬──────┘                           │
│                           │                                  │
│              ┌────────────▼────────────┐                    │
│              │        MacHost          │                     │
│              │  Mode: CLIENT_ONLY      │                     │
│              │  ┌──────────────────┐   │                    │
│              │  │   TCP Server     │   │                    │
│              │  │  :9999           │   │                    │
│              │  └──────┬───────────┘   │                    │
│              └─────────┼───────────────┘                    │
└────────────────────────┼─────────────────────────────────────┘
                         │ JSON over TCP
                         │ (Bluetooth PAN or Wi-Fi)
┌────────────────────────▼─────────────────────────────────────┐
│                     Windows 11 (Client)                      │
│                                                              │
│              ┌──────────────────────────────┐               │
│              │       WindowsClient          │               │
│              │  ┌──────────────────────┐    │               │
│              │  │    TCP Connection    │    │               │
│              │  └──────────┬───────────┘    │               │
│              │             │                │               │
│              │  ┌──────────▼───────────┐    │               │
│              │  │    event_player      │    │               │
│              │  │  (pynput replay)     │    │               │
│              └──┴──────────────────────┴────┘               │
└──────────────────────────────────────────────────────────────┘
```

---

## 동작 모드

| 단축키 (Mac) | 모드 | 설명 |
|---|---|---|
| `Ctrl + Alt + 1` | **HOST_ONLY** | Mac 에서만 입력 처리. 로컬 전용 |
| `Ctrl + Alt + 2` | **CLIENT_ONLY** | 모든 입력을 Windows 로 전송 (기본값) |
| `Ctrl + Alt + 3` | **MIRROR** | Mac + Windows 양쪽 모두 동일 입력 처리 |

모드는 실행 중 단축키로 **실시간 전환** 가능하며, 클라이언트에 즉시 반영됩니다.

---

## 연결 방법

### 방법 1: Bluetooth PAN (블루투스 퍼스널 영역 네트워크) — 권장

Bluetooth PAN 은 별도 Wi-Fi 없이 Bluetooth 만으로 IP 네트워크를 구성합니다.

#### Mac 설정

1. **시스템 설정 → Bluetooth** 에서 Windows PC 와 페어링
2. **시스템 설정 → 공유 → 인터넷 공유** 활성화
   - 공유 대상: Bluetooth PAN
3. Mac 의 Bluetooth PAN IP 확인:
   ```bash
   ifconfig | grep -A4 bridge
   # 또는
   networksetup -listallnetworkservices
   ```

#### Windows 설정

1. **설정 → Bluetooth 및 기타 디바이스** → Mac 과 페어링
2. 작업 표시줄 알림 영역 → Bluetooth 아이콘 → **개인 영역 네트워크에 가입**
3. 연결된 후 IP 확인:
   ```cmd
   ipconfig
   ```
4. Mac 의 IP 를 `client/config.py` 의 `HOST_IP` 에 설정

### 방법 2: 동일 Wi-Fi 네트워크

Mac 과 Windows 가 같은 Wi-Fi 에 연결된 경우:

```bash
# Mac 에서 IP 확인
ipconfig getifaddr en0
```

---

## 설치 및 실행

### 사전 요구사항

- Python 3.10 이상 (Mac / Windows 모두)
- Mac: **시스템 설정 → 개인 정보 보호 및 보안 → 접근성** 에서 Terminal 권한 부여 필수

### Mac 호스트 설치 및 실행

```bash
# 1. 의존성 설치
pip install -r requirements_mac.txt

# 2. 실행 (프로젝트 루트에서)
python -m host.mac_host
```

출력 예시:
```
[10:30:00] INFO Mac 호스트 시작 | 초기 모드: client_only
[10:30:00] INFO 바인드 주소: 0.0.0.0:9999
[10:30:00] INFO 클라이언트 연결 대기 중... (0.0.0.0:9999)
```

### Windows 클라이언트 설치 및 실행

```cmd
REM 1. 의존성 설치
pip install -r requirements_windows.txt

REM 2. Mac IP 설정 후 실행
set KMS_HOST=192.168.0.100
python -m client.windows_client
```

---

## 프로젝트 구조

```
/
├── readme.md
├── requirements_mac.txt
├── requirements_windows.txt
│
├── shared/
│   ├── __init__.py
│   └── protocol.py          # 이벤트 프로토콜, 직렬화/역직렬화
│
├── host/                    # Mac 에서 실행
│   ├── __init__.py
│   ├── config.py            # 포트, 단축키, 모드 설정
│   ├── event_capture.py     # pynput 키보드·마우스 캡처
│   └── mac_host.py          # 메인 호스트 애플리케이션
│
└── client/                  # Windows 에서 실행
    ├── __init__.py
    ├── config.py            # 호스트 IP, 포트 설정
    ├── event_player.py      # pynput 이벤트 재현
    └── windows_client.py    # 메인 클라이언트 애플리케이션
```

---

## 통신 프로토콜

TCP 소켓 위에서 JSON 직렬화. 각 메시지: `[4byte 길이 헤더] + [JSON payload]`

| 이벤트 타입 | 설명 | 주요 필드 |
|---|---|---|
| `key_press` / `key_release` | 키보드 | `key`, `modifiers` |
| `mouse_move` | 마우스 이동 | `x`, `y`, `dx`, `dy` |
| `mouse_press` / `mouse_release` | 버튼 | `x`, `y`, `button` |
| `mouse_scroll` | 스크롤 | `x`, `y`, `dx`, `dy` |
| `mode_change` | 모드 전환 | `mode` |
| `heartbeat` | 연결 유지 | — |

---

## Mac 접근성 권한

pynput 으로 전역 키보드·마우스 이벤트를 캡처하려면 **접근성 권한**이 필요합니다.

1. **시스템 설정 → 개인 정보 보호 및 보안 → 접근성**
2. 자물쇠 클릭 → 관리자 비밀번호 입력
3. `Terminal` (또는 실행 앱) 을 목록에 추가하고 체크

---

## 문제 해결

| 증상 | 원인 | 해결 |
|---|---|---|
| Connection refused | 방화벽 차단 | Mac/Windows 에서 포트 9999 허용 |
| 키 캡처 안됨 | Mac 접근성 권한 없음 | 위 접근성 설정 참조 |
| 마우스 속도 이상 | 민감도 설정 | `client/config.py` `MOUSE_SENSITIVITY` 조정 |
| Bluetooth IP 모름 | PAN 설정 미완료 | Wi-Fi 방법으로 먼저 테스트 |

---

## 보안 주의사항

> 이 소프트웨어는 모든 키 입력(비밀번호 포함)을 네트워크로 전송합니다.
> **신뢰할 수 있는 사설 네트워크** 에서만 사용하세요.
> 공용 Wi-Fi 에서 사용 금지.
