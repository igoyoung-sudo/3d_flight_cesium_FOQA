# Reflight3D 배포 가이드

## 개요
ATR 72-600 비행 데이터 3D 시각화 웹 애플리케이션

**도메인**: reflight3d.flywithdata.com
**포트**: 8084 (직접 접근) 또는 80/443 (Traefik 경유)

---

## 배포 방법

### 1. 기존 시스템에 영향 없이 배포

현재 라즈베리파이에서 실행 중인 다른 서비스들과 충돌하지 않도록 설계되었습니다.

```bash
# 1. 프로젝트 디렉토리로 이동
cd /home/pi/3d_flight_censium/FOQA

# 2. Docker 이미지 빌드 및 실행
docker-compose up -d --build

# 3. 로그 확인
docker-compose logs -f flight-viewer

# 4. 상태 확인
docker ps | grep reflight3d
```

### 2. 접속 방법

#### 옵션 A: 직접 포트 접근 (권장)
```
http://<라즈베리파이-IP>:8084
```

#### 옵션 B: Traefik 도메인 접근
기존 Traefik이 설정되어 있다면:
```
https://reflight3d.flywithdata.com
```

---

## 포트 사용 현황

**새로 사용하는 포트**: 8084 (다른 서비스와 충돌 없음)

**기존 시스템 포트**:
- 80, 443: 기존 Traefik (self-hosted-ai-starter-kit)
- 8080: foqa-frontend
- 8083: fsds-frontend
- 8001: predictive-qa-web
- 3000: open-webui
- 3001: flowise
- 5678: n8n

---

## 데이터 업데이트

비행 데이터를 업데이트하려면:

```bash
# 1. parsing.py 실행하여 새 JSON 생성
python parsing.py

# 2. 생성된 파일 확인
ls -lh RE_refined_sim.json

# 3. Docker 컨테이너 재시작 (자동 반영)
docker-compose restart flight-viewer
```

볼륨 마운트로 연결되어 있어 파일만 교체하면 즉시 반영됩니다.

---

## 3D 모델 추가

ATR 72-600 모델이 없는 경우:

```bash
# 모델 디렉토리 생성
mkdir -p 3d_model/atr72

# GLTF 모델 파일 배치
cp <모델파일경로>/scene.gltf 3d_model/atr72/
cp <모델파일경로>/*.bin 3d_model/atr72/
cp <모델파일경로>/*.png 3d_model/atr72/

# 권한 설정
chmod -R 755 3d_model/
```

---

## Traefik 도메인 설정

기존 Traefik과 연동하려면:

### 1. 네트워크 확인
```bash
docker network ls | grep traefik
```

### 2. docker-compose.yml에서 네트워크명 수정
현재 설정:
```yaml
networks:
  self-hosted-ai-starter-kit_default:
    external: true
```

Traefik 네트워크가 다른 이름이면 수정:
```yaml
networks:
  <실제_traefik_네트워크명>:
    external: true
```

### 3. DNS 설정
`reflight3d.flywithdata.com`을 라즈베리파이 IP로 A 레코드 추가

---

## 문제 해결

### 컨테이너가 시작되지 않음
```bash
# 로그 확인
docker-compose logs flight-viewer

# 포트 충돌 확인
sudo netstat -tlnp | grep 8084

# 컨테이너 재시작
docker-compose restart flight-viewer
```

### JSON 파일을 찾을 수 없음
```bash
# 파일 존재 확인
ls -lh RE_refined_sim.json

# 컨테이너 내부 확인
docker exec reflight3d-viewer ls -lh /usr/share/nginx/html/
```

### 3D 모델이 로드되지 않음
브라우저 콘솔(F12)에서 GLTF 로드 오류 확인:
```
3D 모델 경로: /3d_model/atr72/scene.gltf
```

---

## 중지 및 제거

```bash
# 컨테이너 중지
docker-compose stop

# 컨테이너 제거 (데이터는 보존)
docker-compose down

# 컨테이너 및 이미지 완전 제거
docker-compose down --rmi all
```

---

## 성능 최적화

### Nginx 캐싱 설정
대용량 JSON 파일의 로딩 속도를 높이려면 Nginx 설정 수정:

```nginx
location ~* \.(json|gltf|bin)$ {
    expires 1h;
    add_header Cache-Control "public, immutable";
}
```

### Gzip 압축 확인
```bash
curl -H "Accept-Encoding: gzip" -I http://localhost:8084/RE_refined_sim.json
```

응답 헤더에 `Content-Encoding: gzip`이 있어야 함

---

## 보안 권장사항

1. **방화벽 설정**: 8084 포트를 내부 네트워크로만 제한
2. **HTTPS 사용**: Traefik을 통한 HTTPS 접근 권장
3. **인증 추가**: 민감한 비행 데이터인 경우 Basic Auth 설정

```yaml
labels:
  - "traefik.http.middlewares.reflight3d-auth.basicauth.users=user:$$apr1$$..."
  - "traefik.http.routers.reflight3d.middlewares=reflight3d-auth,reflight3d-compress"
```

---

## 기술 스택

- **웹 서버**: Nginx (Alpine Linux)
- **컨테이너**: Docker + Docker Compose
- **리버스 프록시**: Traefik v2 (기존 인스턴스 활용)
- **시각화**: Cesium.js v1.105
- **차트**: Chart.js v4.4.0

---

## 문의

문제 발생 시:
1. 로그 확인: `docker-compose logs -f`
2. 브라우저 콘솔 확인: F12 → Console 탭
3. Nginx 접근 로그: `docker exec reflight3d-viewer cat /var/log/nginx/access.log`
