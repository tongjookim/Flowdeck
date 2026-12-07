# Flow Deck — 안드로이드 태블릿용 PC/Mac 원격 컨트롤러

갤럭시 노트 프로 12.2 (`SM-P905F0` / `viennalte`, LineageOS 17.1)를
**상용 엘가토 스트림덱 같은 하드웨어형 매크로 패드**로 만드는 프로젝트입니다.

```
[태블릿] Flow Deck 앱 ──Wi-Fi──> [PC / Mac] *_agent.py ──> 키보드 · 앱 실행
[태블릿] Flow Deck 앱 ──Bluetooth HID──> [PC / Mac]  (에이전트 불필요)
[Windows] Deck Manager GUI ──adb + broadcast──> [태블릿] 실시간 레이아웃 반영
```

---

## 1. 주요 기능

| 항목 | 내용 |
|---|---|
| 화면 | 상용 스트림덱 느낌의 라운드 기기 프레임 + `FLOW DECK` 브랜드 헤더 |
| 키 | 3행 × 5열 광택 키, 페이지 무제한(좌우 스와이프) |
| 테마 | **블랙**(컬러 그라데이션 키) / **화이트**(검정 광택 키 + 컬러 글로우) 실시간 전환 |
| 아이콘 | **VectorDrawable(SVG) 35종** — 이모지가 아닌 벡터, 편집창에서 선택 |
| 하단 도크 | 커스텀 버튼(최대 12개), 가로 스크롤, `+`로 추가 / 길게 눌러 편집·삭제 |
| 액션 5종 | 단축키 / 미디어 키 / 앱·URL 실행 / 텍스트 입력(한글) / 명령 실행 |
| 연결 | Wi-Fi(PC 에이전트) · 블루투스 HID 키보드 · 둘 다自动 폴백 |
| 기본 앱 | Claude, PuTTY, MS Word, MS Excel, Spotify |
| PC 관리 | Windows GUI에서 **추가·삭제·드래그앤드롭 순서 변경 → 태블릿 실시간 반영** |
| 자동 실행 | Windows 작업 스케줄러 / macOS launchd |

---

## 2. 폴더 구조

```
FlowDeck/
├── app/
│   ├── build/outputs/apk/debug/app-debug.apk   # 빌드 결과
│   ├── src/main/java/kr/co/su_wan/streamdeck/
│   │   ├── MainActivity.java        # 화면 · 테마 · 도크 · 설정 · 실시간 갱신 수신
│   │   ├── DeckStore.java           # SharedPreferences 구성 저장/로드
│   │   ├── DeckButton.java          # 버튼 모델 (JSON 직렬화, 이모지→벡터 마이그레이션)
│   │   ├── DeckPageAdapter.java     # ViewPager2 3×5 그리드
│   │   ├── DeckTheme.java           # 블랙/화이트 팔레트
│   │   ├── GlassBackground.java     # 광택 키 + 컬러 글로우 레이어
│   │   ├── IconCatalog.java         # 벡터 아이콘 35종 카탈로그
│   │   ├── BtHid.java               # 블루투스 HID 키보드 (BR/EDR)
│   │   └── PcClient.java            # PC 에이전트 HTTP 클라이언트
│   ├── src/main/res/drawable/
│   │   ├── ic_deck_*.xml            # 벡터 아이콘 35종
│   │   ├── device_frame_*.xml       # 기기 본체 프레임
│   │   ├── bg_glass_*.xml / dock_bg_*.xml / key_bg.xml
│   │   └── ic_brand.xml / ic_settings.xml / ic_launcher.xml / dot.xml
│   ├── src/main/res/layout/
│   │   ├── activity_main.xml / item_key.xml / item_dock_key.xml
│   │   └── dialog_edit_key.xml / dialog_settings.xml
│   ├── src/main/AndroidManifest.xml
│   ├── build.gradle.kts / proguard-rules.pro
│   └── src/main/res/values/{themes,colors,strings}.xml
├── pc/
│   ├── pc_agent.py                  # Windows 에이전트 (SendInput / HTTP 8765)
│   ├── pc_agent_mac.py              # macOS 에이전트 (AppleScript / HTTP 8765)
│   ├── deck_manager.pyw             # ★ Windows 관리 GUI (tkinter)
│   ├── run_deck_manager.bat         # 관리 GUI 실행
│   ├── deck_config.json             # 관리 GUI 설정 (버튼 레이아웃)
│   ├── run_agent.bat / run_agent_mac.command
│   ├── run_agent_service.bat        # 서비스용 무한 재시작 래퍼
│   ├── register_service.ps1         # 작업 스케줄러 등록
│   ├── firewall_allow.bat           # 8765 인바운드 허용
│   ├── bt_repair_windows.ps1        # 블루투스 HID 페어링 복구 도우미
│   ├── install_mac_service.sh / uninstall_mac_service.sh
│   └── agent.log                    # 에이전트 로그
├── build.gradle.kts / settings.gradle.kts / gradle.properties
├── gradlew / gradlew.bat / gradle/wrapper/*
├── README.md / AGENTS.md
└── FlowDeck.apk                   # (바탕화면 사본에 포함) 설치용 APK
```

---

## 3. 빠른 시작

### 3-1. PC / Mac 에이전트

두 에이전트는 **동일한 HTTP API**를 씁니다.

| OS | 실행 |
|---|---|
| Windows | `pc\run_agent.bat` 더블클릭 (또는 등록된 작업 스케줄러가 자동 실행) |
| macOS | `chmod +x pc/run_agent_mac.command pc/install_mac_service.sh` → 더블클릭 |

```
GET  /ping                     → {"ok":true,...}
POST /action  {"type":..,"value":..}  → {"ok":true}
헤더 X-Token                   (토큰 사용 시)
```

콘솔에 **여러 IP**가 출력됩니다. 태블릿과 **같은 공유기 대역**을 고르세요.
(이 환경: 태블릿 `172.30.1.30`, PC Wi-Fi `172.30.1.38`)

옵션: `--port 8765 --token 1234 --no-cmd` / Mac은 `--dry-run` 도 지원.

### 3-2. 태블릿 앱

```powershell
$adb = "$env:LOCALAPPDATA\Android\Sdk\platform-tools\adb.exe"
& $adb connect 172.30.1.30:5555
& $adb install -r FlowDeck.apk
& $adb shell am start -n kr.co.su_wan.streamdeck/.MainActivity
```

앱 ⚙ → **PC IP 주소 / 포트 / 토큰** 입력 → **[연결 테스트]** → **저장**.
상단 점이 초록색 + `PC 연결` 이면 정상.

### 3-3. 테마

⚙ → **테마: 블랙 / 화이트** 라디오 → 즉시 전환되어 저장됩니다.

---

## 4. 기본 버튼

### 3×5 그리드 (페이지 1)

| | | | | |
|---|---|---|---|---|
| 복사 `CTRL+C` | 잘라내기 `CTRL+X` | 실행취소 `CTRL+Z` | 저장 `CTRL+S` | 검색 `WIN+S` |
| 볼륨 - | 볼륨 + | 음소거 | 재생/일시정지 | 다음 곡 |
| 구글 | 메모장 | 계산기 | 화면 잠금 | (빈 칸) |

### 하단 커스텀 도크 (9개)

| 이름 | 값 | 비고 |
|---|---|---|
| 캡처 | `WIN+SHIFT+S` | 단축키 |
| 작업 관리자 | `CTRL+SHIFT+ESC` | 단축키 |
| 탐색기 | `WIN+E` | 단축키 |
| PC 잠금 | `rundll32.exe user32.dll,LockWorkStation` | 명령 |
| **Claude** | `claude` | 에이전트가 `C:\`에서 실행 경로 자동 탐색 → 없으면 스토어 AUMID |
| **PuTTY** | `C:\Program Files\PuTTY\putty.exe` | |
| **MS Word** | `winword.exe` | App Paths 로 해석 / Mac은 `Microsoft Word` |
| **MS Excel** | `excel.exe` | Mac은 `Microsoft Excel` |
| **Spotify** | `https://open.spotify.com` | 미설치 시 웹 버전 |

> **Claude 경로 탐색 순서** (`pc_agent.py`)
> `C:\Program Files\Claude\Claude.exe` → `C:\Program Files (x86)\...` →
> `%LOCALAPPDATA%\Programs\Claude\Claude.exe` → `%LOCALAPPDATA%\Claude\Claude.exe` →
> `%LOCALAPPDATA%\Microsoft\WindowsApps\claude-desktop.exe` →
> 주요 설치 루트 얕은 순회 → **`WindowsApps\Claude_*` 폴더명에서 AUMID 동적 생성**.
> 이 PC에서는 수동 설치본이 없어 스토어 앱(`Claude_pzs8sxrjxfjjc!Claude`)으로 실행됩니다.

---

## 5. Windows 관리 프로그램 (Deck Manager) ★

`pc\run_deck_manager.bat` 더블클릭 (바탕화면의 **Flow Deck 관리자** 바로가기).

다크 테마 카드 보드 UI — 태블릿 화면과 같은 순서로 버튼 카드가 표시됩니다.

| 기능 | 설명 |
|---|---|
| 영역 선택 | 왼쪽 사이드바에서 `하단 도크` / `페이지 N` |
| 추가 | **[＋ 내 PC 앱]** → 이 PC에 설치된 프로그램 247개 목록에서 검색·선택 (아이콘/값 자동) |
| 직접 추가 | 이름·값을 직접 입력 |
| 편집 | 카드 더블클릭 → 이름·아이콘(35종)·종류·값·색상, **실시간 미리보기** |
| 삭제 | 카드 선택 후 [삭제] 또는 Delete 키 |
| **드래그 앤 드롭** | 카드를 끌어 다른 칸에 놓으면 즉시 순서/위치 변경 → 태블릿 실시간 반영 |
| 빈 칸 더블클릭 | 그 칸에 바로 앱 추가 |
| 테마 | 사이드바에서 블랙/화이트 원격 전환 |
| 태블릿에서 가져오기 | adb로 현재 태블릿 구성 읽어오기 |

### 실시간 반영 구조

```
GUI 편집 → deck_config.json 저장
        → adb push  _deck_sync.xml   → run-as cp shared_prefs/streamdeck.xml  (콜드 부팅용)
        → adb push  _deck_live.json  → /data/local/tmp/sd_sync.json          (실시간용)
        → adb shell am broadcast -a kr.co.su_wan.streamdeck.RELOAD
                       --es config /data/local/tmp/sd_sync.json
        → 앱 BroadcastReceiver 가 JSON 직접 읽어 store.applyJson() + applyTheme()
        → 앱 재시작 없이 화면 즉시 갱신
```

> ⚠️ **핵심 함정**: Android `SharedPreferences`는 프로세스가 파일을 메모리에 캐시합니다.
> `run-as cp`로 XML만 덮어써서는 실행 중인 앱이 변화를 못 봅니다.
> 그래서 **순수 JSON을 별도 파일로 푸시하고 broadcast로 경로를 전달**해 캐시를 우회합니다.

---

## 6. 자동 실행 등록 (cron 대체)

### Windows

```powershell
cd pc
powershell -ExecutionPolicy Bypass -File .\register_service.ps1
```

- 작업명 `FlowDeck PC Agent`, 트리거 **로그온 시**
- `run_agent_service.bat` → `pythonw.exe`(콘솔 없음)로 `pc_agent.py` 상주 + 5초 간격 재시작
- 무제한 실행시간, 비정상 종료 시 1분 간격 3회 재시작, 중복 실행 방지
- 로그: `pc\agent.log`
- 해제: `Unregister-ScheduledTask -TaskName 'FlowDeck PC Agent' -Confirm:$false`

### macOS

```bash
cd pc
chmod +x install_mac_service.sh uninstall_mac_service.sh
./install_mac_service.sh
```

- `~/Library/LaunchAgents/kr.co.su_wan.streamdeck.plist`
- `RunAtLoad` + `KeepAlive` → 로그인 시 시작, 죽으면 자동 재시작
- 로그: `~/Library/Logs/streamdeck-agent.log`
- 해제: `./uninstall_mac_service.sh`

> cron `@reboot` 도 가능하지만 프로세스가 죽으면 재시작되지 않으므로 launchd 권장.

---

## 7. 블루투스 HID (에이전트 없이 사용)

Android 9+ `BluetoothHidDevice` 로 태블릿이 블루투스 키보드가 됩니다.

1. 태블릿 ↔ PC/Mac 블루투스 페어링
2. 앱 ⚙ → **기기 선택** → PC 선택 (또는 **재연결**)
3. 상단이 `BT 연결` 로 바뀌면 실제 키 입력으로 전달

### 알려진 문제 (이 환경에서 확인됨)

```
l2c_csm_w4_l2cap_connect_rsp: L2CAP connection rejected, reason=0x0002
```

`0x0002` = **PSM not supported**. HID 앱 등록(`registered=true`)은 정상인데,
Windows가 태블릿을 **오디오(AVRCP) 장치로만** 페어링해 HID PSM(0x0011/0x0013)을
열어주지 않아 15초 뒤 끊깁니다.

**해결** — `pc\bt_repair_windows.ps1` 실행 후:
1. Windows 설정 → `Samsung Galaxy Note Pro 12.2` → **장치 제거**
2. **앱을 켠 상태로 유지** (HID SDP 레코드가 등록되어 있어야 함)
3. Windows → **장치 추가 → Bluetooth** → 태블릿 선택 → **키보드**로 인식되어야 함
4. "키보드 연결 허용" 알림이 뜨면 클릭
5. 앱 ⚙ → **재연결**

> 앱에는 재등록 + 3회 재시도 + 안내 다이얼로그가 들어 있습니다.
> `cmd` 액션은 블루투스 미지원 → 자동으로 Wi-Fi 쪽으로 전송됩니다.

---

## 8. 문제 해결

| 증상 | 해결 |
|---|---|
| 오프라인 | 에이전트 실행 / IP 확인 / 방화벽 8765 |
| IP가 여러 개 | 태블릿과 같은 공유기 대역 선택 |
| 드래그 후 안 바뀜 | `adb devices` 연결 확인, 관리 프로그램 하단 로그 확인 |
| 단축키 무반응 | 대상 앱에 포커스 / Mac은 손쉬운 사용 권한 |
| Mac에서 한글 | ⌘V 클립보드 방식 → 손쉬운 사용 권한 필요 |
| BT 15초 뒤 끊김 | 위 7번 재페어링 |
| Claude가 안 열림 | `pc_agent.py` 가 `C:\`에서 경로 재탐색 (로그에 표시) |

---

## 9. 빌드

```powershell
$env:JAVA_HOME = "C:\Program Files\Zulu\zulu-17"
cd "<프로젝트 폴더>"
.\gradlew.bat assembleDebug
```

| 항목 | 값 |
|---|---|
| 패키지 | `kr.co.su_wan.streamdeck` |
| compileSdk / minSdk / targetSdk | 36 / 24 / 34 |
| AGP / Gradle | 8.2.2 / 8.2 |
| Java | 17 |
| 의존성 | AppCompat 1.7.1, Material 1.13.0, ViewPager2 1.1.0, RecyclerView 1.3.2 |

APK: `app\build\outputs\apk\debug\app-debug.apk`

### 맥 에이전트 동작 정리

| 액션 | macOS |
|---|---|
| 단축키 | `System Events` `keystroke` / `key code` (⌘=`CMD`/`WIN`, ⌥=`ALT`, ⌃=`CTRL`) |
| 텍스트 | `pbcopy` → ⌘V → 클립보드 복원 (한글 완전 지원) |
| 볼륨 | `set volume output volume` ±10, 음소거 토글 |
| 재생 | Music → Spotify → iTunes, 없으면 스페이스바 |
| 앱/URL | `open` / `open -a` |
| 명령 | `/bin/zsh -c` |

**필수 권한**: 시스템 설정 → 개인 정보 보호 및 보안 → 손쉬운 사용 → Terminal/iTerm/Python 허용.
