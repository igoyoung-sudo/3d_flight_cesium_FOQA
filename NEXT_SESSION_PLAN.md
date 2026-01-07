# 다음 세션 작업 계획: Raw Data 파싱 기능 개선

## 📋 현재 상태 (2026-01-06)

### 완료된 작업
1. ✅ CSV 파일 파싱 및 JSON 변환 (`parse_csv_flight.py`)
   - HL5264 CSV 파일 → Cesium JSON + Chart JSON 변환
   - 909개 파라미터 처리
   - 2,182 프레임 데이터 생성

2. ✅ 3D 시각화 뷰어 (`csv_viewer.html`)
   - Cesium.js 기반 비행 경로 시각화
   - 실시간 고도/헤딩/시간 표시

3. ✅ 차트 분석 페이지 (`chart_analysis.html`)
   - 909개 파라미터 검색 및 선택
   - 다중 라인차트 동시 표시

4. ✅ Docker 배포
   - http://192.168.45.26:8084/
   - https://reflight3d.flywithdata.com/

### 기존 파서 현황

#### 1. `parsing.py` (기존 바이너리 파서)
- **입력**: RE.DAT (11MB 바이너리 FDR 데이터)
- **처리**: 12-bit BNR 데이터 디코딩
- **출력**: RE_sim.json (위도/경도/고도/자세)
- **특징**:
  - Endian 자동 감지
  - 특정 Word 위치 하드코딩 (GPS2: Word 469, 472)
  - BNR 값 변환 로직 포함

#### 2. `parsing_temp.py` (SIL 기반 전체 파라미터 파서)
- **입력**:
  - rawdata/REC00020.DAT (바이너리)
  - SIL_31-6010_frame_V4_issue00.xls (파라미터 정의)
- **처리**:
  - MOD 10470 항공기 특수 구조 처리 (256 words Data + 768 words Padding)
  - 적용된 MOD 리스트 필터링
  - 1024 word 프레임 재구성
- **출력**: HL5264_Flight_Data_REC00020.csv (909개 파라미터)
- **특징**:
  - SIL 파일에서 파라미터 정의 자동 로드
  - EMBODIED/NOT EMBODIED 조건 확인
  - BNR/BCD/Discrete 타입 자동 변환

#### 3. `parse_csv_flight.py` (CSV to JSON 변환기)
- **입력**: HL5264_Flight_Data_REC*.csv
- **처리**: CSV → JSON 변환, Invalid 값 필터링 (5600-5800)
- **출력**:
  - *_cesium.json (3D 뷰어용)
  - *_chart.json (차트 분석용)
  - *_meta.json (메타데이터)
- **한계**:
  - ❌ ARINC 429 인코딩 디코딩 없음
  - ❌ 편명/날짜 디코딩 없음
  - ❌ 항공기 등록번호 추출 없음

---

## 🎯 다음 세션 목표: 통합 파서 개발

### 목표
**Raw DAT 파일 → 완전히 디코딩된 JSON (편명, 날짜, 항공기 정보 포함)**

### 주요 개선 사항

#### 1. ARINC 429 디코딩 모듈 개발 (`arinc429_decoder.py`)

**디코딩 필요 항목:**

| 파라미터 | CSV 컬럼 | 현재 값 (예) | 디코딩 목표 |
|---------|---------|-------------|-----------|
| **편명** | A/C Flight ident 1 character 1-10 | 0, 924, 116 | 실제 편명 (예: KE123) |
| **항공기 등록번호** | A/C Ident 1-9 | 206, 207 | HL5264 |
| **날짜** | Date (year/month/day) | 3, 195, 6 | 2024-07-14 |
| **4096 Ident Code** | 4096 Ident Code | 3512 | Squawk 코드 |
| **Pitch Attitude** | Pitch Attitude 1/2 | 5759.56 | -30° ~ +30° |
| **Roll Attitude** | Roll Attitude 1/2 | 5759.56 | -180° ~ +180° |

**ARINC 429 인코딩 타입:**
- **BNR (Binary Number Representation)**: Pitch, Roll, GPS 등
- **BCD (Binary Coded Decimal)**: 날짜, 시간, Squawk 코드
- **Discrete**: On/Off, 상태 플래그
- **Character (6-bit)**: 편명, 항공기 등록번호

**참고 자료:**
- ARINC 429 Specification
- ATR 72-600 DFDR Frame Definition (SIL_31-6010_frame_V4_issue00.xls)
- MOD 10470 특수 구조 문서

#### 2. `parsing_temp.py` 개선

**추가할 기능:**
```python
# 1. ARINC 429 Character 디코딩 (6-bit encoding)
def decode_arinc_character(value):
    """
    ARINC 429 6-bit character encoding to ASCII
    ' ' = 0, 'A' = 1, ..., '9' = 36
    """
    # TODO: 구현
    pass

# 2. BCD (Binary Coded Decimal) 디코딩
def decode_bcd(value):
    """
    4-bit BCD encoding
    예: 0x3512 → 3512 (Squawk code)
    """
    # TODO: 구현
    pass

# 3. 날짜 디코딩 (Day of Year)
def decode_flight_date(year_val, month_val, day_val):
    """
    year: offset from base year
    month: day of year (1-366)
    day: ???
    """
    # TODO: 구현
    pass

# 4. Invalid 값 감지 및 처리
def is_invalid_value(value, param_type):
    """
    NCD (No Computed Data) 값 감지
    - BNR: 5600-5800 범위
    - Discrete: 특정 패턴
    """
    # TODO: 구현
    pass
```

**통합 흐름:**
```
DAT 파일
  → read_and_align_data() [MOD 10470 구조 처리]
  → load_parameter_def() [SIL 파일에서 파라미터 정의]
  → decode_parameters() [ARINC 429 디코딩] ← 새로 추가!
  → CSV 출력 (디코딩된 값)
```

#### 3. `parse_csv_flight.py` 개선

**추가할 기능:**
```python
# 1. 항공기 메타데이터 추출
def extract_aircraft_metadata(csv_data):
    """
    CSV에서 항공기 정보 추출 및 디코딩
    Returns: {
        "aircraft_registration": "HL5264",
        "flight_number": "KE123",  # 디코딩됨
        "flight_date": "2024-07-14",  # 디코딩됨
        "squawk_code": "3512",  # 디코딩됨
        "departure_time_utc": "00:29:01"
    }
    """
    # TODO: 구현
    pass

# 2. Cesium JSON에 메타데이터 포함
cesium_data = {
    "metadata": extract_aircraft_metadata(csv_data),
    "frames": [...]
}
```

**출력 JSON 구조 개선:**
```json
{
  "metadata": {
    "aircraft_registration": "HL5264",
    "flight_number": "KE123",
    "flight_date": "2024-07-14",
    "departure_time_utc": "00:29:01",
    "squawk_code": "3512",
    "data_source": "HL5264_Flight_Data_REC00019.csv",
    "total_frames": 1239,
    "duration_seconds": 1352,
    "parsed_at": "2026-01-06T16:24:00"
  },
  "frames": [
    {
      "t": 0,
      "time": 0.0,
      "lat": 0.078621,
      "lon": 81.210938,
      "alt": 2792.0,
      "p": 2.5,      // ← 디코딩된 Pitch (기존: 5759.56)
      "r": -1.2,     // ← 디코딩된 Roll (기존: 5759.56)
      "h": 94.48
    }
  ]
}
```

---

## 📝 작업 순서

### Phase 1: ARINC 429 디코딩 모듈 개발
**예상 시간**: 2-3시간

1. **연구 및 분석**
   - [ ] ARINC 429 Specification 문서 확인
   - [ ] SIL Excel 파일에서 인코딩 타입 확인
   - [ ] 샘플 데이터로 인코딩 패턴 분석

2. **디코딩 함수 구현** (`arinc429_decoder.py`)
   - [ ] `decode_bnr()` - BNR 값 변환
   - [ ] `decode_bcd()` - BCD 값 변환
   - [ ] `decode_character()` - 6-bit character to ASCII
   - [ ] `decode_discrete()` - Discrete 값 해석
   - [ ] `is_ncd()` - Invalid/NCD 값 감지

3. **단위 테스트 작성**
   - [ ] 각 디코딩 함수 테스트
   - [ ] 실제 CSV 데이터로 검증

### Phase 2: parsing_temp.py 개선
**예상 시간**: 2시간

1. **ARINC 디코딩 통합**
   - [ ] `arinc429_decoder.py` import
   - [ ] SIL 파일에서 파라미터 타입 정보 추출
   - [ ] 파라미터 타입별 디코딩 적용

2. **특수 파라미터 처리**
   - [ ] 편명 디코딩 (A/C Flight ident 1-10)
   - [ ] 항공기 등록번호 디코딩 (A/C Ident 1-9)
   - [ ] 날짜 디코딩 (Date year/month/day)
   - [ ] Squawk 코드 디코딩 (4096 Ident Code)

3. **출력 CSV 개선**
   - [ ] 디코딩된 값을 추가 컬럼으로 저장
   - [ ] `*_decoded` 컬럼 추가 (예: `Flight_Number_decoded`)

### Phase 3: parse_csv_flight.py 개선
**예상 시간**: 1-2시간

1. **메타데이터 추출**
   - [ ] `extract_aircraft_metadata()` 함수 추가
   - [ ] CSV에서 디코딩된 정보 읽기

2. **JSON 출력 구조 개선**
   - [ ] Cesium JSON에 metadata 섹션 추가
   - [ ] Chart JSON에 metadata 섹션 추가

3. **뷰어 UI 개선**
   - [ ] `csv_viewer.html`에 항공기 정보 표시
   - [ ] `chart_analysis.html`에 메타데이터 표시

### Phase 4: 테스트 및 검증
**예상 시간**: 1시간

1. **전체 파이프라인 테스트**
   ```bash
   # DAT → CSV (디코딩됨)
   python parsing_temp.py

   # CSV → JSON (메타데이터 포함)
   python parse_csv_flight.py
   ```

2. **뷰어 확인**
   - [ ] 3D 뷰어에서 비행 경로 확인
   - [ ] 차트에서 디코딩된 값 확인
   - [ ] 메타데이터 표시 확인

3. **문서 업데이트**
   - [ ] CLAUDE.md 업데이트
   - [ ] README 작성

---

## 🔍 디코딩 참고 정보

### ARINC 429 Character Encoding (6-bit)
```
Value  Character   Value  Character
-----  ---------   -----  ---------
0      (space)     19     S
1      A           20     T
2      B           21     U
...               ...
17     Q           36     9
18     R
```

### BNR (Binary Number Representation)
```python
# 12-bit signed BNR
def decode_bnr_12bit(value, scale, offset=0):
    """
    value: 12-bit raw value (0-4095)
    scale: scaling factor
    offset: zero offset
    """
    # Sign bit at bit 12
    if value & 0x800:  # negative
        signed_value = -(4096 - value)
    else:
        signed_value = value

    return signed_value * scale + offset

# 예: Pitch Attitude
# Word 42, MOD 10470, Scale: 0.0878906°
pitch_raw = 2048  # 예시
pitch_deg = decode_bnr_12bit(pitch_raw, 0.0878906)
# → 179.68° (실제로는 offset 적용 필요)
```

### Invalid/NCD 값 패턴
```python
# BNR 파라미터의 NCD 값
NCD_BNR_PATTERNS = {
    'typical': (5600, 5800),  # 대부분
    'specific': {
        'altitude': 8191,      # 최대값
        'speed': 4095          # 최대값
    }
}

# Discrete 파라미터의 NCD 값
NCD_DISCRETE = {
    'fail': 4095,
    'invalid': 0
}
```

---

## 📁 파일 구조

```
FOQA/
├── parsing_temp.py              # [수정] SIL 기반 파서 + ARINC 디코딩
├── parse_csv_flight.py          # [수정] CSV to JSON + 메타데이터
├── arinc429_decoder.py          # [신규] ARINC 429 디코딩 모듈
├── csv_viewer.html              # [수정] 메타데이터 표시 추가
├── chart_analysis.html          # [수정] 메타데이터 표시 추가
├── parsing.py                   # [유지] 기존 바이너리 파서
├── SIL_31-6010_frame_V4_issue00.xls  # 파라미터 정의
├── rawdata/
│   ├── REC00019.DAT
│   └── REC00020.DAT
├── HL5264_Flight_Data_REC00019.csv         # [기존]
├── HL5264_Flight_Data_REC00019_decoded.csv # [신규] 디코딩됨
├── HL5264_Flight_Data_REC00019_cesium.json
├── HL5264_Flight_Data_REC00019_chart.json
└── HL5264_Flight_Data_REC00019_meta.json
```

---

## ✅ 체크리스트

### 준비 사항
- [ ] ARINC 429 Specification 문서 확보
- [ ] SIL Excel 파일 분석 (파라미터 타입, 스케일 팩터)
- [ ] 샘플 데이터 준비 (디코딩 테스트용)

### 개발
- [ ] `arinc429_decoder.py` 개발
- [ ] `parsing_temp.py` 개선
- [ ] `parse_csv_flight.py` 개선
- [ ] 뷰어 UI 업데이트

### 테스트
- [ ] 단위 테스트
- [ ] 통합 테스트
- [ ] 실제 데이터 검증

### 배포
- [ ] Docker 이미지 재빌드
- [ ] 문서 업데이트
- [ ] 사용자 가이드 작성

---

## 📚 참고 자료

1. **ARINC 429 Specification**
   - https://en.wikipedia.org/wiki/ARINC_429
   - Binary encoding formats (BNR, BCD, Discrete)

2. **ATR 72-600 DFDR Frame Definition**
   - `ref_document/SIL_31-6010_frame_V4_issue00.xls`
   - `ref_document/mod.txt`

3. **기존 작업 참고**
   - `CLAUDE.md` - 프로젝트 개요
   - `parsing.py:11-19` - BNR 변환 로직
   - `parsing.py:104-114` - Word 위치 매핑

4. **디버그 스크립트**
   - `debug_parsing.py`
   - `diagnose_parsing.py`
   - `test_parsing_phase2.py`

---

## 💡 예상 결과

### Before (현재)
```json
{
  "t": 0,
  "lat": 0.078621,
  "lon": 81.210938,
  "alt": 2792.0,
  "p": 0.0,           // ← Invalid (디코딩 안됨)
  "r": 0.0,           // ← Invalid (디코딩 안됨)
  "h": 94.48
}
```

### After (목표)
```json
{
  "metadata": {
    "aircraft_registration": "HL5264",
    "flight_number": "KE123",
    "flight_date": "2024-07-14",
    "departure_time_utc": "00:29:01",
    "squawk_code": "3512"
  },
  "frames": [
    {
      "t": 0,
      "time": 0.0,
      "timestamp": "00:29:01",
      "lat": 0.078621,
      "lon": 81.210938,
      "alt": 2792.0,
      "p": 2.5,          // ← 디코딩된 Pitch
      "r": -1.2,         // ← 디코딩된 Roll
      "h": 94.48,
      "cas": 145,        // ← 추가 파라미터
      "mach": 0.23,
      "flight_phase": "Takeoff"
    }
  ]
}
```

---

## 🚀 Quick Start (다음 세션)

```bash
# 1. 현재 세션 복구
cd /home/pi/3d_flight_censium/FOQA
cat NEXT_SESSION_PLAN.md

# 2. ARINC 디코딩 모듈 개발
touch arinc429_decoder.py
# [코드 작성]

# 3. 파서 개선
# parsing_temp.py 수정

# 4. 테스트
python parsing_temp.py
python parse_csv_flight.py

# 5. Docker 재배포
docker compose build
docker compose up -d
```

---

**작성일**: 2026-01-06
**다음 세션**: ARINC 429 디코딩 모듈 개발부터 시작
