✈️ Reflight3D FOQA 시각화 고도화 계획 (Ver 2.2)1. 개요 (Overview)본 프로젝트는 ATR 72-600의 FOQA 데이터를 활용하여 정밀한 비행 재현을 수행한다. 특히 데이터 정제(Cleaning) 레이어를 도입하여, 로우 데이터의 이상치(Outlier)로 인한 시각적 왜곡(직각 선, 고도 점프 등)을 제거하고 물리적으로 타당한 비행 궤적을 구현하는 데 중점을 둔다.2. 핵심 구현 범위 (Core Scope)2.1 데이터 신뢰성 확보 (Data Integrity & Cleaning) 🆕데이터 파싱 직후 시각화 전 단계에서 수행되는 전처리 로직입니다.이상치 제거 (Outlier Detection): 항공기의 물리적 한계(최대 속도, 최대 상승률 등)를 벗어나는 데이터 포인트 자동 식별 및 제거.고도/위경도 스무딩 (Noise Reduction): * 이동 평균 필터(Moving Average): 미세한 떨림 제거.칼만 필터(Kalman Filter): 위경도와 속도 데이터를 결합하여 가장 가능성 높은 비행 경로를 추정, 직각 꺾임 현상 방지.시간 동기화 및 보간 (Interpolation): 데이터가 누락된 구간을 선형(Linear) 또는 큐빅 스플라인(Cubic Spline) 보간법으로 채워 부드러운 움직임 구현.2.2 공간 시각 참조 기능 (Spatial Visual Reference)수직 투영선 (Vertical Projection): 기체와 지면 간의 실시간 거리 시각화.물리 기반 궤적 (Smoothed Trail): 정제된 데이터를 바탕으로 매끄러운 비행 리본(Ribbon) 생성.벡터 가이드: 실제 기수 방향(Heading)과 이동 궤적(Track)의 편차 표시.2.3 ATR 72-600 PFD 및 조종 입력 시각화PFD: 실제 기종과 동일한 속도/고도 테이프 및 ADI 구현.Yoke & Pedals: 조종사의 입력(Aileron, Elevator, Rudder)을 실시간 애니메이션으로 투영.3. 상세 개발 단계 (Development Roadmap)Phase 0: 데이터 전처리 엔진 개발 (Data Preprocessing) 🆕[ ] Sanity Check 로직: 이전 프레임과 현재 프레임의 위경도 거리가 비정상적(예: 1초에 1km 이동)일 경우 보간값으로 대체.[ ] 고도 급변 방지: 고도 데이터에 저주파 필터(Low-pass Filter)를 적용하여 '점프' 현상 억제.[ ] 궤적 최적화: Cesium의 HermitePolynomialApproximation을 사용하여 꺾임 없는 부드러운 선 구현.Phase 1: Cesium 공간 참조 및 자세 제어[ ] 6-DOF 자세 동기화: Pitch, Roll, Heading 데이터를 정제하여 기체의 떨림 없는 회전 구현.[ ] 지형 적응형 투영: Cesium World Terrain을 기반으로 지면 높이에 정확히 닿는 수직선 구현.Phase 2: ATR 72 PFD 및 조종계통 UI[ ] PFD Canvas 렌더러: 데이터 필터링이 완료된 값을 받아 흔들림 없는 계기 표시.[ ] Yoke/Pedal 동기화: 조종 입력 데이터의 노이즈를 제거하여 요크가 부들부들 떨리는 현상 방지.4. 이상치 처리 전략 (Outlier Handling Strategy) 🆕문제 현상원인해결 방안지도상 직각 선낮은 샘플링 주기 또는 위경도 튐Cubic Spline 보간을 적용하여 데이터 사이를 곡선으로 연결고도 갑자기 변함센서 오차 또는 기록 오류Threshold Check: 초당 고도 변화가 ±6,000ft 이상일 경우 에러로 간주하고 이전 값 유지기체 모델 떨림각도 데이터 노이즈Exponential Smoothing: new_val = (alpha * current) + (1-alpha * previous) 적용5. 기술적 구현 팁: 칼만 필터(Kalman Filter) 예시위경도가 튀는 문제를 해결하기 위한 의사코드입니다.JavaScript// 단순화된 위치 추정 로직
function getSmoothedPosition(rawData) {
    if (isPhysicallyImpossible(rawData)) {
        return interpolateFromPrevious(lastValidData);
    }
    // 칼만 필터 또는 이동 평균 적용
    return applyKalmanFilter(rawData.lat, rawData.lon, rawData.alt);
}

function isPhysicallyImpossible(data) {
    const verticalRate = Math.abs(data.alt - lastAlt) / deltaTime;
    const horizontalSpeed = calculateDistance(data, lastData) / deltaTime;
    // ATR 72의 한계치(예: 400kts, 4000fpm)를 넘으면 이상치로 판단
    return (verticalRate > 4000 || horizontalSpeed > 400);
}
