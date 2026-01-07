# 좌표계 및 자세 데이터 동기화 가이드

## 항공기 자세 표현 개요

### 1. 항공 데이터 좌표계 (ATR 72-600 FDR)

**오일러 각도 (Euler Angles)**:
- **Heading (방위각, ψ)**: 0° = 북쪽, 시계방향 증가 (0-360°)
- **Pitch (피치, θ)**: 양수 = 기수 위로, 음수 = 기수 아래로 (-90° ~ +90°)
- **Roll (롤, φ)**: 양수 = 우측 날개 아래로, 음수 = 좌측 날개 아래로 (-180° ~ +180°)

**좌표계 규약**: NED (North-East-Down)
- X축: 북쪽 (North)
- Y축: 동쪽 (East)
- Z축: 아래 (Down)

**회전 순서**: Yaw(Z) → Pitch(Y) → Roll(X) (항공 표준)

---

### 2. Cesium 좌표계 (Web 3D Visualization)

**좌표계 규약**: ENU (East-North-Up)
- X축: 동쪽 (East)
- Y축: 북쪽 (North)
- Z축: 위 (Up)

**HeadingPitchRoll 정의**:
```javascript
new Cesium.HeadingPitchRoll(heading, pitch, roll)
```
- **Heading**: 북쪽(Y축) 기준, 시계방향 라디안 (0 ~ 2π)
- **Pitch**: 수평면 기준 위쪽 각도 라디안 (-π/2 ~ π/2)
- **Roll**: 진행 방향 기준 시계방향 라디안 (-π ~ π)

**회전 순서**: 항공 데이터와 동일 (Heading-Pitch-Roll)

---

### 3. GLTF 모델 좌표계

**일반적인 항공기 모델 축 방향**:
- **X축**: 기수 방향 (앞)
- **Y축**: 우측 날개 방향 (오른쪽)
- **Z축**: 위 (Up)

**Cesium의 기본 객체 방향**:
- **X축**: 동쪽 (East)
- **Y축**: 북쪽 (North)
- **Z축**: 위 (Up)

**문제점**:
- 모델의 X축(기수)이 동쪽을 가리킴
- 항공 데이터의 Heading=0°(북쪽)일 때 모델은 동쪽을 향함
- **해결**: Heading에 -90° 오프셋 적용 (동쪽 → 북쪽)

---

## 좌표 변환 로직

### 항공 데이터 → Cesium 변환

```javascript
// 1. FDR 데이터에서 읽은 값 (예시)
const fdrHeading = 45;   // 북동쪽 (45도)
const fdrPitch = 10;     // 기수 10도 위로
const fdrRoll = -5;      // 좌측 날개 5도 아래로

// 2. 라디안 변환
const heading = Cesium.Math.toRadians(fdrHeading);
const pitch = Cesium.Math.toRadians(fdrPitch);
const roll = Cesium.Math.toRadians(fdrRoll);

// 3. 모델 축 보정
const modelOffset = Cesium.Math.toRadians(-90);

// 4. Cesium HeadingPitchRoll 생성
const hpr = new Cesium.HeadingPitchRoll(
  heading + modelOffset,  // 45° - 90° = -45° (북동쪽에서 북서쪽으로 보정)
  pitch,                  // 10° (변환 없음)
  roll                    // -5° (변환 없음)
);

// 5. 위치 기준 Quaternion 생성 (지구 곡률 반영)
const position = Cesium.Cartesian3.fromDegrees(lon, lat, alt);
const orientation = Cesium.Transforms.headingPitchRollQuaternion(position, hpr);
```

---

## 모델 방향 검증 방법

### 1. 시각적 확인

**테스트 자세**: Heading=0°, Pitch=0°, Roll=0° (수평 비행, 북쪽 방향)

**예상 결과**:
- 항공기 기수가 정북쪽을 가리킴
- 날개가 수평 (좌우 기울기 없음)
- 기수가 수평선과 평행 (상하 기울기 없음)

**디버깅**:
```javascript
// 콘솔에서 자세 확인
console.log(`Heading: ${fdrHeading}°, Model Heading: ${fdrHeading + headingOffset}°`);
```

### 2. UI 슬라이더를 통한 실시간 보정

웹 인터페이스에 "모델 축 보정" 슬라이더가 추가되었습니다:

```
Heading 오프셋: -90°
[슬라이더: -180° ~ +180°]
```

**사용 방법**:
1. 비행 데이터를 로드하고 재생
2. Heading=0° 구간을 찾아 일시정지
3. 항공기가 북쪽을 향하지 않으면 슬라이더 조정
4. 올바른 오프셋 값을 찾으면 코드에 반영

**일반적인 오프셋 값**:
- `-90°`: X축이 기수 방향인 모델 (가장 일반적)
- `0°`: Y축이 기수 방향인 모델
- `+90°`: -X축이 기수 방향인 모델
- `180°`: -Y축이 기수 방향인 모델

---

## Quaternion 보간 (Slerp)

### 왜 Quaternion을 사용하는가?

**오일러 각도의 문제점**:
1. **짐벌락 (Gimbal Lock)**: 특정 각도에서 자유도 손실
2. **보간 품질**: 선형 보간 시 부자연스러운 회전
3. **다중 경로**: 같은 자세를 여러 각도로 표현 가능

**Quaternion의 장점**:
1. **짐벌락 없음**: 모든 자세를 안정적으로 표현
2. **Slerp (구면 선형 보간)**: 최단 경로로 부드러운 회전
3. **유일성**: 하나의 자세는 하나의 Quaternion (부호 제외)

### Cesium의 자동 Slerp

```javascript
// Quaternion 샘플 속성 생성
const orientationProperty = new Cesium.SampledProperty(Cesium.Quaternion);

// 선형 보간 알고리즘 (Quaternion은 자동으로 Slerp 적용)
orientationProperty.setInterpolationOptions({
  interpolationDegree: 1,
  interpolationAlgorithm: Cesium.LinearApproximation
});

// 각 프레임의 Quaternion 샘플 추가
orientationProperty.addSample(time, quaternion);
```

Cesium은 내부적으로 Quaternion 선형 보간 시 **Slerp**를 자동 적용합니다.

---

## 고급 자세 변환

### 1. 속도 벡터 기반 자세 보정

GPS 데이터만 있고 자세 데이터가 없는 경우:

```javascript
// 두 점 사이의 방위각 계산
const p1 = Cesium.Cartographic.fromDegrees(lon1, lat1);
const p2 = Cesium.Cartographic.fromDegrees(lon2, lat2);

const ellipsoid = Cesium.Ellipsoid.WGS84;
const geodesic = new Cesium.EllipsoidGeodesic(p1, p2);

const heading = geodesic.startHeading;  // 진행 방향 자동 계산
```

### 2. 자기 편차 보정

FDR의 Heading은 자북(Magnetic North) 기준일 수 있음:

```javascript
// 툴루즈의 자기 편차: 약 0.5° 동쪽 (2025년 기준)
const magneticDeclination = 0.5;

const trueHeading = magneticHeading + magneticDeclination;
```

### 3. 롤/피치 부호 검증

FDR 파라미터 정의를 확인:

```
ref_document/SIL_31-6010_frame_V4_issue00.xls
```

- **Pitch**: BNR 형식, 부호 비트 확인 필요
- **Roll**: BNR 형식, 부호 비트 확인 필요

부호가 반대인 경우:
```javascript
const roll = Cesium.Math.toRadians(-data.r);  // 부호 반전
```

---

## 트러블슈팅

### 문제 1: 항공기가 옆으로 날아감

**원인**: Heading 오프셋이 잘못됨

**해결**:
```javascript
const modelOffset = Cesium.Math.toRadians(-90);  // ±90° 조정
```

### 문제 2: 항공기가 거꾸로 뒤집혀 있음

**원인**: Roll 부호 반전

**해결**:
```javascript
const roll = Cesium.Math.toRadians(-data.r);  // 부호 변경
```

### 문제 3: 상승 시 항공기가 하강함

**원인**: Pitch 부호 반전

**해결**:
```javascript
const pitch = Cesium.Math.toRadians(-data.p);  // 부호 변경
```

### 문제 4: 회전이 부자연스러움

**원인**: Quaternion 보간 문제

**해결**:
```javascript
// 보간 차수 확인
orientationProperty.setInterpolationOptions({
  interpolationDegree: 1,  // 선형 (Slerp)
  interpolationAlgorithm: Cesium.LinearApproximation
});
```

---

## 참고 자료

### Cesium 좌표계
- [Cesium Coordinate Systems](https://cesium.com/learn/cesiumjs/ref-doc/Transforms.html)
- [HeadingPitchRoll API](https://cesium.com/learn/cesiumjs/ref-doc/HeadingPitchRoll.html)

### Quaternion 수학
- [Slerp (Spherical Linear Interpolation)](https://en.wikipedia.org/wiki/Slerp)
- [Euler Angles vs Quaternions](https://www.euclideanspace.com/maths/geometry/rotations/conversions/eulerToQuaternion/index.htm)

### 항공 좌표계
- ICAO Annex 10: Coordinate Systems for Aviation
- ARINC 429: Digital Information Transfer System
