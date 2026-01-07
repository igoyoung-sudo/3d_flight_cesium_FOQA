# TODO: Phase 2.4 - Control Surface Rigging

## 목표
3D 항공기 모델(GLTF)의 조종면을 실시간 비행 데이터에 따라 움직이도록 구현

## 현재 상태

### ✅ 이미 구현된 것
- Three.js 씬 설정 완료 (cesium_view.html:506-569)
- GLTF 모델 로딩 코드 작성 (cesium_view.html:579-656)
- `updateControlSurfaces()` 메서드 뼈대 작성 (cesium_view.html:687-717)
- 조종면 데이터 파싱 완료 (aileron, elevator, rudder, flaps, spoilers)
- 실시간 데이터 업데이트 로직 완료

### ❌ 미구현
- **GLTF 노드 식별 및 매핑**
- **조종면별 회전 축(pivot) 설정**
- **실제 조종면 움직임 적용**

---

## 작업 단계

### Phase 1: GLTF 모델 구조 분석 (30분-1시간)

#### 1.1 모델 파일 확인
**파일:** `3d_model/atr72/scene.gltf`

```bash
# GLTF 파일 구조 확인
cat 3d_model/atr72/scene.gltf | python3 -m json.tool | head -100

# 노드 이름 확인
python3 << 'EOF'
import json

with open('3d_model/atr72/scene.gltf') as f:
    gltf = json.load(f)

print("=== GLTF 노드 목록 ===\n")
if 'nodes' in gltf:
    for i, node in enumerate(gltf['nodes']):
        name = node.get('name', f'Node_{i}')
        print(f"{i:3d}: {name}")
        if 'children' in node:
            print(f"     Children: {node['children']}")

print(f"\n총 {len(gltf.get('nodes', []))}개 노드")
EOF
```

#### 1.2 조종면 노드 찾기
**찾아야 할 노드:**
- Aileron (좌/우 보조날개)
  - `aileron_left` 또는 `aileron_l`
  - `aileron_right` 또는 `aileron_r`
- Elevator (승강타)
  - `elevator_left` 또는 `elevator_l`
  - `elevator_right` 또는 `elevator_r`
- Rudder (방향타)
  - `rudder`
- Flaps (플랩)
  - `flap_left` 또는 `flap_l`
  - `flap_right` 또는 `flap_r`
- Spoilers (스포일러)
  - `spoiler_left` 또는 `spoiler_l`
  - `spoiler_right` 또는 `spoiler_r`

**검색 스크립트:**
```bash
python3 << 'EOF'
import json

with open('3d_model/atr72/scene.gltf') as f:
    gltf = json.load(f)

keywords = ['aileron', 'elevator', 'rudder', 'flap', 'spoiler', 'wing', 'tail']

print("=== 조종면 관련 노드 검색 ===\n")
for i, node in enumerate(gltf.get('nodes', [])):
    name = node.get('name', '').lower()
    for keyword in keywords:
        if keyword in name:
            print(f"Node {i:3d}: {node.get('name')}")
            if 'rotation' in node:
                print(f"  Rotation: {node['rotation']}")
            if 'translation' in node:
                print(f"  Translation: {node['translation']}")
            break
EOF
```

---

### Phase 2: 조종면 노드 식별 및 Pivot 생성 (1-2시간)

#### 2.1 ThreeJSRenderer 클래스 수정
**파일:** `cesium_view.html`

**위치:** `loadAircraftModel()` 메서드 (579-656번 줄)

**현재 코드:**
```javascript
loadAircraftModel() {
  const loader = new THREE.GLTFLoader();
  loader.load(
    '3d_model/atr72/scene.gltf',
    (gltf) => {
      this.aircraftModel = gltf.scene;
      // ... 기본 설정

      // TODO: 조종면 노드 찾기
      this.scene.add(this.aircraftModel);
    },
    // ...
  );
}
```

**수정할 코드:**
```javascript
loadAircraftModel() {
  const loader = new THREE.GLTFLoader();
  loader.load(
    '3d_model/atr72/scene.gltf',
    (gltf) => {
      this.aircraftModel = gltf.scene;
      this.aircraftModel.scale.set(0.5, 0.5, 0.5);

      // Center model
      const box = new THREE.Box3().setFromObject(this.aircraftModel);
      const center = box.getCenter(new THREE.Vector3());
      this.aircraftModel.position.sub(center);

      // Enable shadows
      this.aircraftModel.traverse((child) => {
        if (child.isMesh) {
          child.castShadow = true;
          child.receiveShadow = true;
          if (child.material) {
            child.material.metalness = 0.6;
            child.material.roughness = 0.4;
          }
        }
      });

      // ===== 새로 추가: 조종면 노드 식별 =====
      this.identifyControlSurfaces(gltf.scene);

      this.scene.add(this.aircraftModel);
      console.log('✓ Aircraft model loaded');
    },
    (xhr) => {
      console.log(`Loading model: ${(xhr.loaded / xhr.total * 100).toFixed(0)}%`);
    },
    (error) => {
      console.error('❌ Model loading failed:', error);
      alert('3D 모델을 불러올 수 없습니다. 3d_model/atr72/scene.gltf 파일을 확인하세요.');
    }
  );
}

// ===== 새로 추가: 조종면 노드 식별 메서드 =====
identifyControlSurfaces(model) {
  console.log('🔍 조종면 노드 검색 중...');

  const surfaceMap = {
    aileron: ['aileron', 'aileron_l', 'aileron_r', 'aile'],
    elevator: ['elevator', 'elevator_l', 'elevator_r', 'elev'],
    rudder: ['rudder', 'rudd'],
    flap: ['flap', 'flap_l', 'flap_r'],
    spoiler: ['spoiler', 'spoiler_l', 'spoiler_r']
  };

  model.traverse((child) => {
    if (!child.name) return;

    const nameLower = child.name.toLowerCase();

    // Aileron 검색
    if (surfaceMap.aileron.some(keyword => nameLower.includes(keyword))) {
      console.log(`  ✓ Aileron 발견: ${child.name}`);
      this.createControlSurfacePivot('aileron', child, 'x');
    }

    // Elevator 검색
    if (surfaceMap.elevator.some(keyword => nameLower.includes(keyword))) {
      console.log(`  ✓ Elevator 발견: ${child.name}`);
      this.createControlSurfacePivot('elevator', child, 'x');
    }

    // Rudder 검색
    if (surfaceMap.rudder.some(keyword => nameLower.includes(keyword))) {
      console.log(`  ✓ Rudder 발견: ${child.name}`);
      this.createControlSurfacePivot('rudder', child, 'y');
    }

    // Flap 검색
    if (surfaceMap.flap.some(keyword => nameLower.includes(keyword))) {
      console.log(`  ✓ Flap 발견: ${child.name}`);
      this.createControlSurfacePivot('flap', child, 'x');
    }

    // Spoiler 검색
    if (surfaceMap.spoiler.some(keyword => nameLower.includes(keyword))) {
      console.log(`  ✓ Spoiler 발견: ${child.name}`);
      this.createControlSurfacePivot('spoiler', child, 'z');
    }
  });

  console.log('✓ 조종면 노드 식별 완료');
  console.log('  발견된 노드:', Object.keys(this.controlSurfaceNodes));
}

// ===== 새로 추가: Pivot 생성 메서드 =====
createControlSurfacePivot(surfaceType, node, rotationAxis) {
  // Pivot object 생성
  const pivot = new THREE.Object3D();

  // 노드의 부모에 pivot 추가
  const parent = node.parent;
  if (!parent) {
    console.warn(`⚠ ${surfaceType} 노드에 부모가 없습니다.`);
    return;
  }

  // 노드의 위치를 pivot 위치로 설정
  pivot.position.copy(node.position);
  pivot.rotation.copy(node.rotation);

  // 부모에서 노드 제거하고 pivot 추가
  parent.remove(node);
  parent.add(pivot);

  // 노드를 pivot의 자식으로 추가
  node.position.set(0, 0, 0);
  node.rotation.set(0, 0, 0);
  pivot.add(node);

  // controlSurfaceNodes에 저장
  if (!this.controlSurfaceNodes[surfaceType]) {
    this.controlSurfaceNodes[surfaceType] = [];
  }

  this.controlSurfaceNodes[surfaceType].push({
    node: node,
    pivot: pivot,
    axis: rotationAxis,
    originalRotation: pivot.rotation.clone()
  });

  console.log(`  ✓ Pivot 생성: ${surfaceType} (회전축: ${rotationAxis})`);
}
```

---

### Phase 3: 실시간 조종면 움직임 적용 (1시간)

#### 3.1 updateControlSurfaces() 메서드 수정
**파일:** `cesium_view.html`

**위치:** 687-717번 줄

**현재 코드:**
```javascript
updateControlSurfaces(controlData) {
  // Update aileron
  if (this.controlSurfaceNodes.aileron) {
    const rad = THREE.MathUtils.degToRad(controlData.aileron || 0);
    this.controlSurfaceNodes.aileron.pivot.rotation.x = rad;
  }
  // ... 나머지
}
```

**수정할 코드:**
```javascript
updateControlSurfaces(controlData) {
  // Aileron 업데이트 (배열 처리)
  if (this.controlSurfaceNodes.aileron) {
    const aileronAngle = THREE.MathUtils.degToRad(controlData.aileron || 0);

    this.controlSurfaceNodes.aileron.forEach((surface, index) => {
      if (surface.axis === 'x') {
        // 좌/우 aileron은 반대 방향으로 움직임
        const direction = index === 0 ? 1 : -1;
        surface.pivot.rotation.x = surface.originalRotation.x + (aileronAngle * direction);
      }
    });
  }

  // Elevator 업데이트
  if (this.controlSurfaceNodes.elevator) {
    const elevatorAngle = THREE.MathUtils.degToRad(controlData.elevator || 0);

    this.controlSurfaceNodes.elevator.forEach((surface) => {
      if (surface.axis === 'x') {
        surface.pivot.rotation.x = surface.originalRotation.x + elevatorAngle;
      }
    });
  }

  // Rudder 업데이트
  if (this.controlSurfaceNodes.rudder) {
    const rudderAngle = THREE.MathUtils.degToRad(controlData.rudder || 0);

    this.controlSurfaceNodes.rudder.forEach((surface) => {
      if (surface.axis === 'y') {
        surface.pivot.rotation.y = surface.originalRotation.y + rudderAngle;
      }
    });
  }

  // Flaps 업데이트
  if (this.controlSurfaceNodes.flap) {
    const flapAngle = THREE.MathUtils.degToRad(controlData.flaps || 0);

    this.controlSurfaceNodes.flap.forEach((surface) => {
      if (surface.axis === 'x') {
        surface.pivot.rotation.x = surface.originalRotation.x - flapAngle; // 아래로
      }
    });
  }

  // Spoilers 업데이트
  if (this.controlSurfaceNodes.spoiler) {
    const spoilerAngle = controlData.spoilers_l || controlData.spoilers_r || 0;
    const spoilerRad = THREE.MathUtils.degToRad(spoilerAngle * 60); // 0-1 → 0-60도

    this.controlSurfaceNodes.spoiler.forEach((surface, index) => {
      if (surface.axis === 'z') {
        const angle = index === 0 ?
          THREE.MathUtils.degToRad(controlData.spoilers_l * 60) :
          THREE.MathUtils.degToRad(controlData.spoilers_r * 60);
        surface.pivot.rotation.z = surface.originalRotation.z + angle;
      }
    });
  }

  // Update display values (기존 코드 유지)
  document.getElementById('aileronDisplay').textContent =
    `Aileron: ${(controlData.aileron || 0).toFixed(1)}°`;
  document.getElementById('elevatorDisplay').textContent =
    `Elevator: ${(controlData.elevator || 0).toFixed(2)}°`;
  document.getElementById('rudderDisplay').textContent =
    `Rudder: ${(controlData.rudder || 0).toFixed(1)}°`;
  document.getElementById('flapDisplay').textContent =
    `Flaps: ${(controlData.flaps || 0).toFixed(1)}°`;
  document.getElementById('spoilersDisplay').textContent =
    `Spoilers: L=${controlData.spoilers_l || 0} R=${controlData.spoilers_r || 0}`;
}
```

---

### Phase 4: 테스트 및 디버깅 (1-2시간)

#### 4.1 브라우저 콘솔 디버깅

**확인 사항:**
```javascript
// 브라우저 콘솔에서 실행
console.log(threejsRenderer.controlSurfaceNodes);

// 각 조종면 노드 확인
Object.keys(threejsRenderer.controlSurfaceNodes).forEach(key => {
  console.log(`${key}:`, threejsRenderer.controlSurfaceNodes[key]);
});
```

#### 4.2 조종면 움직임 수동 테스트

**브라우저 콘솔에서 실행:**
```javascript
// Aileron 테스트 (±10도)
threejsRenderer.updateControlSurfaces({ aileron: 10 });
setTimeout(() => threejsRenderer.updateControlSurfaces({ aileron: -10 }), 1000);
setTimeout(() => threejsRenderer.updateControlSurfaces({ aileron: 0 }), 2000);

// Elevator 테스트
threejsRenderer.updateControlSurfaces({ elevator: 15 });
setTimeout(() => threejsRenderer.updateControlSurfaces({ elevator: 0 }), 2000);

// Rudder 테스트
threejsRenderer.updateControlSurfaces({ rudder: 20 });
setTimeout(() => threejsRenderer.updateControlSurfaces({ rudder: 0 }), 2000);
```

#### 4.3 문제 해결

**노드를 찾지 못하는 경우:**
```javascript
// 모든 노드 이름 출력
threejsRenderer.aircraftModel.traverse((child) => {
  console.log(child.name || 'unnamed');
});
```

**회전 방향이 잘못된 경우:**
- 회전 축 변경: `x` → `y` → `z`
- 회전 방향 반전: `angle` → `-angle`
- Original rotation 확인

**조종면이 이상하게 변형되는 경우:**
- Pivot 위치 조정 필요
- 노드의 원래 transform 확인
- Bounding box 중심 사용 고려

---

### Phase 5: 최적화 및 마무리 (30분)

#### 5.1 성능 최적화
```javascript
// updateControlSurfaces() 호출 빈도 제한
let lastUpdateTime = 0;
const UPDATE_INTERVAL = 16; // 60 FPS

updateThreeJS() {
  const now = performance.now();
  if (now - lastUpdateTime < UPDATE_INTERVAL) return;
  lastUpdateTime = now;

  // ... update logic
}
```

#### 5.2 Docker 배포
```bash
docker compose build && docker compose up -d
docker logs -f reflight3d-viewer
```

#### 5.3 최종 확인 체크리스트
- [ ] Aileron이 좌/우 반대로 움직이는가?
- [ ] Elevator가 상/하로 움직이는가?
- [ ] Rudder가 좌/우로 움직이는가?
- [ ] Flaps가 아래로 펼쳐지는가?
- [ ] Spoilers가 위로 올라가는가?
- [ ] 움직임이 부드러운가?
- [ ] 각도 범위가 적절한가?
- [ ] 성능 문제가 없는가? (60 FPS 유지)

---

## 참고: ATR 72-600 조종면 사양

### Aileron (보조날개)
- **위치:** 날개 끝
- **기능:** Roll 제어
- **범위:** ±25° (대략)
- **작동:** 좌우 반대 방향

### Elevator (승강타)
- **위치:** 수평 꼬리날개
- **기능:** Pitch 제어
- **범위:** -25° ~ +15° (대략)
- **작동:** 동시에 같은 방향

### Rudder (방향타)
- **위치:** 수직 꼬리날개
- **기능:** Yaw 제어
- **범위:** ±30° (대략)
- **작동:** 좌우 회전

### Flaps (플랩)
- **위치:** 날개 뒷전
- **기능:** 양력 증가 (이착륙)
- **범위:** 0° ~ 30° (5단계: 0, 15, 25, 30°)
- **작동:** 아래로만 펼침

### Spoilers (스포일러)
- **위치:** 날개 윗면
- **기능:** 양력 감소, 속도 브레이크
- **범위:** 0° ~ 60° (대략)
- **작동:** 위로 올라감

---

## 예상 소요 시간
- Phase 1: 30분-1시간 (모델 구조 분석)
- Phase 2: 1-2시간 (노드 식별 및 Pivot 생성)
- Phase 3: 1시간 (실시간 움직임 적용)
- Phase 4: 1-2시간 (테스트 및 디버깅)
- Phase 5: 30분 (최적화 및 배포)

**총 예상 시간: 4-6.5시간**

---

## 대안: 노드를 찾지 못하는 경우

GLTF 모델에 조종면 노드가 명확히 분리되지 않은 경우:

### 옵션 1: 모델 수정
Blender에서 GLTF 파일을 열어 조종면을 별도 객체로 분리

### 옵션 2: 시각적 표시만
조종면 각도를 숫자로만 표시하고 3D 모델은 움직이지 않음

### 옵션 3: 단순화된 모델
기본 도형으로 조종면을 시각화 (디버깅용)

---

## 관련 파일

```
/home/pi/3d_flight_censium/FOQA/
├── cesium_view.html                    # 수정 필요
├── 3d_model/atr72/
│   ├── scene.gltf                      # 분석 필요
│   ├── scene.bin                       # 3D 데이터
│   └── textures/                       # 텍스처
└── TODO_CONTROL_SURFACE_RIGGING.md     # 이 파일
```

---

**작성일:** 2026-01-03
**작성자:** Claude Code
**상태:** 계획 완료, 구현 대기
**연관 작업:** TODO_ENGINE_PARAMETERS.md
