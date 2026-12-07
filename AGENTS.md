# AGENTS.md — 작업 기록 (Flow Deck 프로젝트)

> 이 파일은 지금까지 수행한 작업의 **기록 / 인계 문서**입니다.
> 사용자 안내용 설명서는 `README.md` 참조.

---

## 📁 프로젝트 개요

| 항목 | 내용 |
|---|---|
| 프로젝트명 | Flow Deck |
| 원본 경로 | `C:\Users\tongj\AndroidStudioProjects\FlowDeck` |
| 배포 사본 | `C:\Users\tongj\OneDrive\바탕 화면\FlowDeck` (OneDrive 리다이렉트된 바탕화면) |
| 폴더명 | `FlowDeck` (브랜드 Flow Deck 과 동일). 바탕화면에 `Flow Deck 관리자.lnk` 바로가기 있음 |
| GitHub | https://github.com/tongjookim/Flowdeck.git |
| 패키지명 | `kr.co.su_wan.streamdeck` |
| 언어 | Java (Android) + Python 3 (PC/Mac 에이전트·관리 GUI) |
| compileSdk / minSdk / targetSdk | 36 / 24 / 34 |
| AGP / Gradle / JDK | 8.2.2 / 8.2 / Zulu JDK 17 |
| 앱 표시명 | Flow Deck |
| 버전 | 1.0 (versionCode 1) |
| 대상 기기 | Samsung Galaxy Note Pro 12.2 LTE `SM-P905F0` / `viennalte` |
| 기기 OS | LineageOS 17.1 (Android 10, API 29), `lineage-17.1-20210419-UNOFFICIAL-viennalte` |

---

## 🛠️ 사용 환경

| 항목 | 경로 / 값 |
|---|---|
| 작업 디렉토리 | `C:\Users\tongj\OneDrive\문서\기본 프로젝트` |
| Android SDK | `C:\Users\tongj\AppData\Local\Android\Sdk` |
| adb | `C:\Users\tongj\AppData\Local\Android\Sdk\platform-tools\adb.exe` |
| JDK | `C:\Program Files\Zulu\zulu-17` |
| Python | `C:\Users\tongj\AppData\Local\Programs\Python\Python312\python.exe` (3.12) |
| 태블릿 Wi-Fi / adb | `172.30.1.30` / `172.30.1.30:5555` |
| PC Wi-Fi / 이더넷 | `172.30.1.38` / `61.73.251.37` (Tailscale `100.68.168.27`) |
| PC 이름 / BT MAC | `DESKTOP-4MAAPNB` / `8C:68:BB:A0:07:9A` |
| 태블릿 BT MAC | `A8:7C:01:E1:DB:69` |
| 에이전트 포트 | `8765` (Windows 방화벽 `python.exe` TCP/UDP 인바운드 허용됨) |

---

## 📱 1단계: 태블릿 OS 복구 (선행 작업)

고장 난 커스텀 OS → **클린 LineageOS 17.1** 플래싱. 모든 조작은 USB/adb/Odin으로 원격 수행.

### 진행 기록

1. 순정 4.4.2 `P905F0UANG2` Odin AP 플래시 → 부트 체인 복구 (`PID_6860` MTP 정상)
2. TWRP `recovery.img`를 `boot.img`로 이름만 바꿔 `twrp-as-boot.tar` 생성 → Odin AP 플래시
   - 버튼 입력 없이 TWRP 부팅 + adb 확보가 목적
   - `adb devices` → `bed558a7 recovery` (TWRP 3.2.2-0)
3. 파티션 확인
   ```
   boot=mmcblk0p14  recovery=mmcblk0p15  system=mmcblk0p23
   cache=mmcblk0p24 userdata=mmcblk0p26  efs=mmcblk0p11
   ```
4. TWRP `recovery.img`를 `p15`에 `dd` (MD5 `20c6cea2945e100aefae2aa0588fb753` 일치 확인)
5. `p26`(userdata), `p24`(cache), `p23`(system) `mke2fs -t ext4` 포맷
6. **문제**: boot 파티션으로 부팅한 TWRP는 패널 초기화 실패로 crash-restart loop
   - `cannot find/open a drm device`, `failed to mmap framebuffer`
   - `twrp install` 이 FIFO에서 무한 대기 → kill
7. **해결**: `adb reboot recovery` → `p15`의 TWRP로 부팅 (`androidboot.boot_recovery=1`)
   - `/sbin/recovery` 정상, MTP·테마 로드 완료
8. ROM `/tmp/rom.zip` (473,497,359 B) 푸시 후 `twrp install`
   - 블록 기반 OTA (`system.new.dat.br` 445MB + `boot.img`)
   - `Patching system image unconditionally... script succeeded: result was [1.000000]`
9. `adb reboot` → **LineageOS 17.1 첫 부팅 성공**

### 관련 파일

`C:\Users\tongj\Downloads\SM-P905F0_LineageOS\`
- `lineage-17.1-20210419-UNOFFICIAL-viennalte.zip`
- `twrp-as-boot.tar`, `twrp-3.2.2-0-viennaltexx.img.tar`
- `open_gapps-arm-10.0-pico-20220215.zip` (선택, 미설치)
- `P905F0UANG2_P905F0KOOANG2_P905F0UANF2_HOME.tar.md5` (복구용 순정)

### 알려진 제약

- KNOX 영구 트립, 한국 모델 통화 불가
- LOS 17.1의 "internal fault" 코스메틱 메시지
- IR 블라스터는 LOS 14.1에서만 동작
- 4.4.2 부트로더 + 5.0.2 트리 빌드 조합 → 모뎀/RIL 동작은 미검증 리스크
- USB 디버깅을 켜도 **USB ADB 인터페이스가 안 올라오는** 증상이 있어
  **Wi-Fi adb (`172.30.1.30:5555`)를 주 경로로 사용** (네트워크 스캔으로 5555 개방 호스트 발견)

---

## 🧩 2단계: Flow Deck 앱 개발

### 결정 사항

- 사용자 선택: **PC 원격 제어 + 3×5 그리드 + 페이지 전환**
- 다운로드 모드(`PID_685D`)는 Odin/LOKE만 가능 → adb 불가
- 버튼 편집 = 길게 누르기, 빈 버튼 탭 = 추가
- 설정은 `SharedPreferences` 의 `deck_json` 한 개 JSON 문자열로 관리

### 핵심 소스 파일

| 파일 | 역할 |
|---|---|
| `MainActivity.java` | 화면 · 테마 · 도크 · 설정 다이얼로그 · 블루투스 · **실시간 갱신 BroadcastReceiver** |
| `DeckStore.java` | pages/dock/host/port/token/bt/theme 저장·로드, `applyJson()` |
| `DeckButton.java` | 버튼 모델, JSON 직렬화, 이모지 → 벡터 아이콘 마이그레이션 |
| `DeckPageAdapter.java` | ViewPager2 3×5 그리드, 테마별 키 렌더링 |
| `DeckTheme.java` | 블랙/화이트 팔레트, drawable 리소스 매핑 |
| `GlassBackground.java` | 광택 키 + 컬러 글로우 `LayerDrawable` |
| `IconCatalog.java` | 벡터 아이콘 35종 카탈로그 (`ic_deck_*.xml`) |
| `BtHid.java` | `BluetoothHidDevice` HID 키보드, 재등록/재시도 로직 |
| `PcClient.java` | PC 에이전트 HTTP (`/ping`, `/action`, `X-Token`) |

### 작업 순서 (chronological)

1. 프로젝트 스캐폴딩 — 기존 `PrivacyProtection`의 Gradle 래퍼/설정 재사용
2. 기본 3×5 그리드 + 페이지 전환 + 버튼 편집 다이얼로그
3. `PcClient` + Windows `pc_agent.py` (SendInput 기반 단축키/미디어/앱/텍스트/cmd)
4. **Wi-Fi adb 연결 문제 해결** — USB ADB 인터페이스 미노출 → `172.30.1.30:5555` 로 `adb connect`
5. 앱 빌드·설치 성공 (`app-debug.apk`)
6. **블루투스 HID 연동** — `BtHid.java` + Manifest 권한 + 설정 UI + HID 디스크립터
7. **SVG(VectorDrawable) 아이콘 35종 생성** — 이모지 전면 교체, 편집창에 아이콘 스피너
8. **유리(글래스) 효과** — `key_bg.xml`, `bg_glass.xml`, `GlassBackground`
9. **하단 커스텀 버튼 도크** — `DeckStore.dock`, `item_dock_key.xml`, 추가/삭제/편집
10. **macOS 에이전트** `pc_agent_mac.py` — AppleScript/`osascript`, 클립보드 ⌘V 한글 입력
11. **자동 실행 등록** — Windows 작업 스케줄러 / macOS launchd
    - 최초 `python.exe` → 콘솔 Ctrl+C로 종료되는 문제 → **`pythonw.exe` + 재시작 루프**로 보강
12. **상용 스트림덱 디자인** — 기기 프레임, 브랜드 헤더, 광택 키, 컬러 글로우
13. **블랙/화이트 테마** — `DeckTheme`, 설정 라디오, 다이얼로그 테마 분리
    - 화이트 테마에서 키 라벨이 검정으로 나오는 버그 → `DeckTheme.keyIcon()` 흰색 고정으로 수정
14. **기본 앱 버튼** — Claude / PuTTY / MS Word / MS Excel / Spotify
15. **Claude 경로 자동 탐색** — `C:\` 우선 탐색 → 스토어 AUMID 동적 폴백
16. **Windows 관리 GUI** `deck_manager.pyw` — 추가/삭제/편집 + 드래그앤드롭 + 실시간 반영
    - 2차 개편: 다크 카드 보드 UI(태블릿과 동일 순서), 사이드바 보드/테마,
      카드 드래그·더블클릭 편집, **내 PC 앱 247개 선택기**(`list_apps.ps1`),
      실시간 미리보기 편집창, 다크 타이틀바, 커스텀 슬림 스크롤바
17. **실시간 동기화 함정 해결** — SharedPreferences 메모리 캐시 우회 (아래 참조)
18. README.md / AGENTS.md 정리 + 바탕화면 배포 사본

---

## ⚠️ 3단계: 핵심 함정 & 해결 (인계 필수)

### (a) SharedPreferences 캐시 — 실시간 동기화가 안 되던 원인

```
증상: adb push + run-as cp 로 shared_prefs/streamdeck.xml 을 바꿔도
      실행 중인 앱 화면이 그대로 (theme·dock 순서 안 바뀜)
원인: Android SharedPreferences 는 프로세스가 XML 을 메모리에 캐시한다.
      외부에서 파일을 덮어써도 sp.getString() 은 캐시된 값을 반환.
      force-stop + 재시작하면 반영됨 → 그래서 "실시간"이 안 됨.
```

**해결**: 2중 푸시
```
① _deck_sync.xml → shared_prefs/streamdeck.xml   (다음 콜드 부팅용, run-as cp)
② _deck_live.json → /data/local/tmp/sd_sync.json (실시간용, 순수 JSON)
③ am broadcast -a kr.co.su_wan.streamdeck.RELOAD --es config /data/local/tmp/sd_sync.json
④ 앱 BroadcastReceiver → FileInputStream 으로 JSON 직접 읽기
   → DeckStore.applyJson(cfg) → store.save() → applyTheme()
```

- `DeckStore.applyJson(String)` 을 `load()` 에서 분리한 것이 핵심
- `/data/local/tmp` 는 mode 666 이라 앱이 읽을 수 있음
- **검증 완료**: 앱 재시작 없이 `SYNC OK` 버튼이 도크 맨 앞으로 이동 + 화이트 테마 전환 확인

### (b) `run-as cp` 중첩 인용 실패

```python
# ❌ 조용히 실패 (adb shell 이 내부 명령 실패도 exit 0 반환)
"run-as pkg sh -c 'cp /data/local/tmp/x.xml shared_prefs/streamdeck.xml'"

# ✅ 직접 인자 전달
"run-as pkg cp /data/local/tmp/x.xml shared_prefs/streamdeck.xml"
```
`deck_manager.pyw._adb()` 는 **stderr 까지 검사**하도록 보강함.

### (c) 블루투스 HID 연결 실패 (미해결 — 사용자 조치 필요)

```
12-06 21:38:33 W bt_stack: l2c_csm_w4_l2cap_connect_rsp:
             L2CAP connection rejected, lcid=0x004d, reason=0x0002
```
- `0x0002` = **PSM not supported**
- Android 측은 정상: `registerAppNative returned 0`, `onAppStatusChanged registered=true`
- Windows PnP 에는 `Samsung Galaxy Note Pro 12.2 Avrcp Transport` 만 있고 **HID 서비스 없음**
- → Windows가 태블릿을 오디오 장치로만 페어링해 HID PSM을 거부
- **해결**: 양쪽 페어링 삭제 → **앱을 켠 상태로** Windows에서 `장치 추가 → Bluetooth` 로 재페어링
- 도우미: `pc\bt_repair_windows.ps1` (Bluetooth 설정 창 자동 오픈 + 안내)
- 앱에 재등록 + 3회 재시도 + 안내 다이얼로그 구현됨
- **Wi-Fi 방식은 정상 동작 중** → 실사용은 Wi-Fi 권장

### (d) Windows 에이전트가 Ctrl+C로 죽던 문제

- `python.exe` 콘솔 + 작업 스케줄러 조합에서 `KeyboardInterrupt` 발생 → 태스크 `Ready`로 종료
- `run_agent_service.bat` 를 **`pythonw.exe` (콘솔 없음) + `ping` 지연 재시작 루프**로 변경
- 재등록: `powershell -ExecutionPolicy Bypass -File pc\register_service.ps1`

### (e) PowerShell 5.1 한글 스크립트 파싱 오류

- UTF-8 BOM 없는 `.ps1` 을 ANSI로 읽어 `')' 가 필요합니다` 오류
- `bt_repair_windows.ps1` 은 **ASCII 영문**으로 작성해 회피

### (f) 기타

- `MainActivity.setTheme(int)` 는 `Activity.setTheme()` 와 시그니처 충돌 → `switchTheme()` 로 rename
- `GradientDrawable` byte 배열의 `0x85` 등 127 초과 값은 `(byte)` 캐스트 필요
- 화이트 테마 키 라벨은 `DeckTheme.textPrimary()`(검정) 가 아니라 `keyIcon()`(흰색) 사용
- 빈 도크를 의도적으로 비웠을 때 `DeckStore.load()` 가 기본값을 되살리지 않도록
  `hasPages` / `hasDock` 플래그 추가
- MTP로 APK 복사는 0바이트로 실패 → Wi-Fi adb 설치가 정답

---

## 📦 4단계: 배포 / 자동 실행 상태

| 항목 | 상태 |
|---|---|
| 태블릿 앱 | 설치·실행 중 (`kr.co.su_wan.streamdeck`), 블랙 테마, `PC 연결` |
| Wi-Fi adb | `172.30.1.30:5555` 연결됨 |
| Windows 에이전트 | 작업 스케줄러 `FlowDeck PC Agent` = **Running**, 8765 응답 |
| PC 에이전트 IP | 태블릿 설정에 `172.30.1.38` 저장됨 |
| `deck_config.json` | 기본 9개 도크 버튼, `theme: 0`, `host: 172.30.1.38` |
| 관리 GUI | `pc\deck_manager.pyw` 문법 검사 통과, 동기화 파이프라인 실기 검증 완료 |
| Mac 에이전트 | 문법 + `--dry-run` 스모크 테스트 통과 (Windows에서 실행 불가) |
| Claude | 스토어 앱 `Claude_pzs8sxrjxfjjc!Claude` 로 실행 확인 |
| PuTTY / Word / Excel | 실제 경로 확인 (`C:\Program Files\PuTTY\putty.exe`, Office16) |
| Spotify | 미설치 → `https://open.spotify.com` 웹 버전 사용 |

---

## 🔄 5단계: 남은 작업 / 다음에 할 일

1. **블루투스 재페어링** — 사용자 수동 조치 필요 (위 (c) 참조)
2. Mac에서 `install_mac_service.sh` 실제 실행 검증 (이 환경은 Windows)
3. Mac의 손쉬운 사용 권한 부여 후 단축키 실동작 확인
4. 원本 프로젝트 폴더를 완전히 삭제할지 여부 결정
   (현재는 바탕화면 사본을 배포본으로 두고 원본은 백업 유지)
5. OpenGApps pico 설치 여부 (현재 미설치, Play Store 없음)

---

## 📝 명령어 모음

```powershell
# 빌드
$env:JAVA_HOME = "C:\Program Files\Zulu\zulu-17"
.\gradlew.bat assembleDebug

# 설치 (Wi-Fi adb)
& $adb connect 172.30.1.30:5555
& $adb install -r app\build\outputs\apk\debug\app-debug.apk
& $adb shell am start -n kr.co.su_wan.streamdeck/.MainActivity

# 실시간 갱신 (관리 GUI가 내부적으로 수행하는 것)
& $adb push _deck_live.json /data/local/tmp/sd_sync.json
& $adb shell am broadcast -a kr.co.su_wan.streamdeck.RELOAD --es config /data/local/tmp/sd_sync.json

# 설정 확인
& $adb exec-out run-as kr.co.su_wan.streamdeck cat shared_prefs/streamdeck.xml

# 에이전트 상태
Invoke-RestMethod http://172.30.1.38:8765/ping
(Get-ScheduledTask -TaskName 'FlowDeck PC Agent').State
```
