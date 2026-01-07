# TODO: 엔진 및 파워 파라미터 추가 작업 계획

## 목표
ATR 72-600 비행 데이터에 엔진/파워 관련 파라미터를 추가하여 FOQA 분석 기능 강화

## 현재 상태
### ✅ 구현 완료
- 기본 비행 파라미터 (lat, lon, alt, spd, pitch, roll, heading)
- 조종면 파라미터 (aileron, elevator, rudder, flaps, spoilers)
- Vertical Speed 계산
- 실시간 비행 파라미터 표시 패널
- Three.js 3D 모델 자세 업데이트

### ❌ 미구현
- 엔진 회전수 (NH1, NH2, NL1, NL2, NP1, NP2)
- 엔진 토크 (Torque - 파라미터 확인 필요)
- 엔진 온도 (ITT - Inter Turbine Temperature)
- 연료 유량 (Fuel Flow)
- Power Lever 위치

---

## 작업 단계

### Phase 1: 파라미터 매핑 확인 (1-2시간)

#### 1.1 Excel 문서에서 정확한 Word 위치 찾기
**파일:** `ref_document/SIL_31-6010_frame_V4_issue00.xls`

**찾아야 할 파라미터:**
```python
target_params = {
    'NH1': None,      # 엔진1 프로펠러 속도 (High pressure rotor speed)
    'NH2': None,      # 엔진2 프로펠러 속도
    'NL1': None,      # 엔진1 저압 터빈 속도 (Low pressure rotor speed)
    'NL2': None,      # 엔진2 저압 터빈 속도
    'NP1': None,      # 엔진1 프로펠러 RPM
    'NP2': None,      # 엔진2 프로펠러 RPM
    'TRQ1': None,     # 엔진1 토크 (Torque)
    'TRQ2': None,     # 엔진2 토크
    'ITT1': None,     # 엔진1 터빈 온도
    'ITT2': None,     # 엔진2 터빈 온도
    'FF1': None,      # 엔진1 연료 유량 (Fuel Flow)
    'FF2': None,      # 엔진2 연료 유량
    'PWR_LVR1': None, # Power Lever 1 위치
    'PWR_LVR2': None, # Power Lever 2 위치
}
```

**작업 스크립트:**
```bash
python3 << 'EOF'
import xlrd

excel_path = 'ref_document/SIL_31-6010_frame_V4_issue00.xls'
workbook = xlrd.open_workbook(excel_path)
sheet = workbook.sheet_by_index(0)

# Word 위치 컬럼 찾기 (보통 0번 또는 1번)
# 파라미터 이름 컬럼 찾기
# Scale factor 컬럼 찾기

# 결과를 engine_params.json으로 저장
EOF
```

**출력 형식:**
```json
{
  "NH1": {"word": 123, "scale": 1.0, "unit": "RPM"},
  "NH2": {"word": 124, "scale": 1.0, "unit": "RPM"},
  ...
}
```

#### 1.2 현재 파싱 코드 분석
**파일:** `parsing.py`, `parse_phase2_full.py`

**확인 사항:**
- `get_bnr_value()` 함수 동작 방식
- 현재 파싱되는 Word 위치 목록
- BNR vs Discrete 데이터 타입 처리

---

### Phase 2: 파서 업데이트 (2-3시간)

#### 2.1 parsing.py 수정
**파일:** `parsing.py`

**수정 위치:** Word position mapping (현재 104-114번 줄)

**추가할 코드 예시:**
```python
# 엔진 파라미터 (Word 위치는 Phase 1에서 확인)
nh1 = get_bnr_value(words[WORD_NH1], scale=1.0)
nh2 = get_bnr_value(words[WORD_NH2], scale=1.0)
nl1 = get_bnr_value(words[WORD_NL1], scale=1.0)
nl2 = get_bnr_value(words[WORD_NL2], scale=1.0)
np1 = get_bnr_value(words[WORD_NP1], scale=1.0)
np2 = get_bnr_value(words[WORD_NP2], scale=1.0)

# Torque (있는 경우)
trq1 = get_bnr_value(words[WORD_TRQ1], scale=1.0)
trq2 = get_bnr_value(words[WORD_TRQ2], scale=1.0)
```

**JSON 출력 업데이트:**
```python
data = {
    "t": frame_idx,
    "lat": lat,
    "lon": lon,
    "alt": alt,
    "spd": spd,
    "p": pitch,
    "r": roll,
    "h": heading,
    # 기존 조종면 파라미터...

    # 새로 추가: 엔진 파라미터
    "nh1": nh1,
    "nh2": nh2,
    "nl1": nl1,
    "nl2": nl2,
    "np1": np1,
    "np2": np2,
    "trq1": trq1 if 'trq1' in locals() else 0,
    "trq2": trq2 if 'trq2' in locals() else 0,
}
```

#### 2.2 parse_phase2_full.py 수정
**파일:** `parse_phase2_full.py`

동일한 엔진 파라미터 추가 (parsing.py와 동일한 로직)

---

### Phase 3: 데이터 재파싱 (10-20분)

#### 3.1 RE.DAT 파싱 실행
```bash
# Phase 2 파서 사용 (더 정확함)
python3 parse_phase2_full.py

# 출력: RE_refined_sim.json (엔진 파라미터 포함)
```

#### 3.2 데이터 검증
```bash
# 첫 프레임 확인
python3 -c "
import json
with open('RE_refined_sim.json') as f:
    data = json.load(f)
    print('첫 프레임 데이터:')
    print(json.dumps(data[0], indent=2))

    # 엔진 파라미터 범위 확인
    nh1_values = [d.get('nh1', 0) for d in data]
    print(f'\nNH1 범위: {min(nh1_values)} ~ {max(nh1_values)}')
"
```

---

### Phase 4: HTML 시각화 업데이트 (2-3시간)

#### 4.1 엔진 파라미터 표시 패널 추가
**파일:** `cesium_view.html`

**위치:** threejsInfo div (현재 354-369번 줄)

**추가할 HTML:**
```html
<div id="threejsInfo">
  <strong>비행 파라미터 (Flight Parameters)</strong>
  <span id="altitudeDisplay">Altitude: -- ft</span>
  <span id="airspeedDisplay">Airspeed: -- kts</span>
  <span id="verticalSpeedDisplay">Vertical Speed: -- fpm</span>
  <span id="headingDisplay">Heading: --°</span>
  <span id="pitchDisplay">Pitch: --°</span>
  <span id="rollDisplay">Roll: --°</span>

  <hr style="margin: 10px 0; border-color: rgba(255,255,255,0.2);">

  <!-- 새로 추가: 엔진 파라미터 -->
  <strong>엔진 파라미터 (Engine Parameters)</strong>
  <div style="display: grid; grid-template-columns: 1fr 1fr; gap: 5px;">
    <span id="nh1Display">NH1: -- RPM</span>
    <span id="nh2Display">NH2: -- RPM</span>
    <span id="np1Display">NP1: -- RPM</span>
    <span id="np2Display">NP2: -- RPM</span>
    <span id="trq1Display">TRQ1: -- %</span>
    <span id="trq2Display">TRQ2: -- %</span>
  </div>

  <hr style="margin: 10px 0; border-color: rgba(255,255,255,0.2);">

  <strong>제어면 상태 (Control Surfaces)</strong>
  ...
</div>
```

#### 4.2 PlaybackController 업데이트
**파일:** `cesium_view.html`

**위치:** updateThreeJS() 메서드 (현재 891-931번 줄)

**추가할 코드:**
```javascript
updateThreeJS() {
  if (!threejsRenderer || !this.flightData) return;

  const frameIdx = Math.floor(this.currentFrame);
  if (frameIdx >= 0 && frameIdx < this.flightData.length) {
    const data = this.flightData[frameIdx];

    // 기존 비행 파라미터 업데이트...

    // 새로 추가: 엔진 파라미터 업데이트
    document.getElementById('nh1Display').textContent =
      `NH1: ${(data.nh1 || 0).toFixed(0)} RPM`;
    document.getElementById('nh2Display').textContent =
      `NH2: ${(data.nh2 || 0).toFixed(0)} RPM`;
    document.getElementById('np1Display').textContent =
      `NP1: ${(data.np1 || 0).toFixed(0)} RPM`;
    document.getElementById('np2Display').textContent =
      `NP2: ${(data.np2 || 0).toFixed(0)} RPM`;
    document.getElementById('trq1Display').textContent =
      `TRQ1: ${(data.trq1 || 0).toFixed(1)} %`;
    document.getElementById('trq2Display').textContent =
      `TRQ2: ${(data.trq2 || 0).toFixed(1)} %`;

    // 기존 조종면 업데이트...
  }
}
```

#### 4.3 엔진 차트 추가 (선택사항)
**파일:** `cesium_view.html`

Chart.js를 사용하여 엔진 파라미터 차트 추가:
- NH1/NH2 차트 (프로펠러 속도)
- TRQ1/TRQ2 차트 (토크)

**HTML 수정:**
```html
<div id="chartContainer">
  <div class="chart-wrapper">
    <canvas id="altitudeChart"></canvas>
  </div>
  <div class="chart-wrapper">
    <canvas id="speedChart"></canvas>
  </div>
  <div class="chart-wrapper">
    <canvas id="controlSurfaceChart"></canvas>
  </div>
  <!-- 새로 추가 -->
  <div class="chart-wrapper">
    <canvas id="engineChart"></canvas>
  </div>
</div>
```

---

### Phase 5: 테스트 및 배포 (30분)

#### 5.1 로컬 테스트
```bash
# HTML을 브라우저에서 직접 열어서 테스트
firefox cesium_view.html
# 또는
python3 -m http.server 8000
```

**확인 사항:**
- [ ] 엔진 파라미터가 표시되는가?
- [ ] 값이 실시간으로 업데이트되는가?
- [ ] 값의 범위가 합리적인가? (NH: 0-2000 RPM, TRQ: 0-100%)
- [ ] 브라우저 콘솔에 에러가 없는가?

#### 5.2 Docker 빌드 및 배포
```bash
# Docker 재빌드
docker compose build

# 배포
docker compose up -d

# 확인
docker compose ps
docker logs reflight3d-viewer
```

#### 5.3 최종 확인
- [ ] http://localhost:8084 접속 확인
- [ ] https://reflight3d.flywithdata.com 접속 확인
- [ ] 모든 엔진 파라미터 표시 확인
- [ ] 차트 동작 확인

---

## 참고 문서

### ATR 72-600 엔진 스펙
- **엔진:** Pratt & Whitney Canada PW127M
- **NH (High pressure rotor):** 0-100% (약 0-52,000 RPM)
- **NL (Low pressure rotor):** 0-100% (약 0-33,000 RPM)
- **NP (Propeller):** 0-100% (약 0-1,200 RPM)
- **Torque:** 0-100% (최대 약 5,071 shp)

### 파일 위치
```
/home/pi/3d_flight_censium/FOQA/
├── RE.DAT                              # 원본 FDR 데이터
├── parsing.py                          # 메인 파서
├── parse_phase2_full.py                # Phase 2 파서 (MSB+LSB)
├── RE_refined_sim.json                 # 파싱된 JSON (재생성 필요)
├── cesium_view.html                    # 시각화 HTML
├── ref_document/
│   └── SIL_31-6010_frame_V4_issue00.xls  # DFDR 프레임 정의
└── TODO_ENGINE_PARAMETERS.md           # 이 파일
```

---

## 예상 소요 시간
- Phase 1: 1-2시간 (Excel 분석)
- Phase 2: 2-3시간 (파서 수정)
- Phase 3: 10-20분 (재파싱)
- Phase 4: 2-3시간 (HTML 업데이트)
- Phase 5: 30분 (테스트/배포)

**총 예상 시간: 6-9시간**

---

## 추가 고려사항

### 1. PFD (Primary Flight Display) 구현
사용자가 요청한 ATR 72-600 PFD 계기판 구현:
- Attitude Indicator (자세계)
- Airspeed Indicator
- Altimeter
- Vertical Speed Indicator
- Heading Indicator
- Power/Torque Gauges

→ 별도 작업으로 계획 필요 (`TODO_PFD_DISPLAY.md`)

### 2. 데이터 품질 검증
엔진 파라미터가 파싱되지 않거나 0으로만 나올 경우:
- Excel 문서에서 Word 위치 재확인
- BNR scale factor 확인
- MOD 값 확인 (ref_document/mod.txt 참조)

### 3. 성능 최적화
많은 파라미터 추가 시 렌더링 성능 고려:
- Chart.js 업데이트 빈도 조절
- 불필요한 DOM 업데이트 최소화

---

## 작업 시작 명령어

```bash
# 1. Excel 분석 스크립트 실행
cd /home/pi/3d_flight_censium/FOQA
python3 analyze_engine_params.py  # 작성 필요

# 2. 파서 업데이트 후 재파싱
python3 parse_phase2_full.py

# 3. HTML 수정 후 배포
docker compose build && docker compose up -d

# 4. 로그 확인
docker logs -f reflight3d-viewer
```

---

**작성일:** 2026-01-03
**작성자:** Claude Code
**상태:** 계획 완료, 구현 대기
