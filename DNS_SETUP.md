# reflight3d.flywithdata.com DNS 설정 가이드

## 현재 상태

✅ **Docker 컨테이너**: 정상 실행 중 (포트 8084)
✅ **Traefik 라벨**: 올바르게 설정됨
✅ **Traefik 인식**: 컨테이너가 Traefik에 등록됨
✅ **HTTP 리다이렉트**: HTTP → HTTPS 리다이렉트 작동
⏳ **DNS 설정**: 아직 미완료

---

## DNS 설정 방법

### 1. 도메인 DNS 관리 페이지 접속

`flywithdata.com` 도메인의 DNS 설정 페이지로 이동합니다.
(예: Cloudflare, AWS Route 53, GoDaddy, Namecheap 등)

### 2. A 레코드 추가

| 유형 | 이름 | 값 | TTL |
|------|------|------|-----|
| **A** | `reflight3d` | `192.168.45.26` | 300 (5분) |

**또는 외부 IP 사용 (권장)**:

```bash
# 라즈베리파이의 외부 IP 확인
curl ifconfig.me
```

외부 IP가 `123.456.78.90`이라면:

| 유형 | 이름 | 값 | TTL |
|------|------|------|-----|
| **A** | `reflight3d` | `123.456.78.90` | 300 |

### 3. DNS 전파 확인 (약 5-10분 소요)

```bash
# DNS 조회
nslookup reflight3d.flywithdata.com

# 또는
dig reflight3d.flywithdata.com
```

결과 예시:
```
Server:		8.8.8.8
Address:	8.8.8.8#53

Non-authoritative answer:
Name:	reflight3d.flywithdata.com
Address: 192.168.45.26
```

---

## 접속 테스트

### DNS 전파 전 (로컬 테스트)

라즈베리파이에서만 접속 가능:

```bash
# /etc/hosts에 추가 (이미 완료)
echo "127.0.0.1 reflight3d.flywithdata.com" | sudo tee -a /etc/hosts

# 테스트
curl -k https://reflight3d.flywithdata.com
```

### DNS 전파 후 (전 세계 접속 가능)

브라우저에서 접속:

```
https://reflight3d.flywithdata.com
```

**참고**: 처음 접속 시 Let's Encrypt 인증서가 자동으로 발급됩니다 (약 30초 소요).

---

## 포트 포워딩 (외부 접속 시 필요)

라즈베리파이가 공유기 뒤에 있다면 포트 포워딩 필요:

### 공유기 설정

1. 공유기 관리 페이지 접속 (보통 `192.168.0.1` 또는 `192.168.1.1`)
2. **포트 포워딩** 또는 **가상 서버** 메뉴 이동
3. 다음 규칙 추가:

| 서비스 이름 | 외부 포트 | 내부 IP | 내부 포트 | 프로토콜 |
|-------------|-----------|---------|-----------|----------|
| HTTP | 80 | 192.168.45.26 | 80 | TCP |
| HTTPS | 443 | 192.168.45.26 | 443 | TCP |

**주의**: 포트 80, 443은 이미 Traefik이 사용 중이므로 추가 설정 불필요.

---

## Traefik 라우팅 확인

현재 Traefik 설정:

```yaml
# HTTP 라우터 (HTTPS로 리다이렉트)
- traefik.http.routers.reflight3d-http.rule=Host(`reflight3d.flywithdata.com`)
- traefik.http.routers.reflight3d-http.entrypoints=web
- traefik.http.routers.reflight3d-http.middlewares=reflight3d-https-redirect

# HTTPS 라우터 (메인)
- traefik.http.routers.reflight3d-https.rule=Host(`reflight3d.flywithdata.com`)
- traefik.http.routers.reflight3d-https.entrypoints=websecure
- traefik.http.routers.reflight3d-https.tls=true
- traefik.http.routers.reflight3d-https.tls.certresolver=mytlschallenge

# 서비스
- traefik.http.services.reflight3d.loadbalancer.server.port=80
```

---

## SSL 인증서 (Let's Encrypt)

DNS가 올바르게 설정되면 Traefik이 자동으로 SSL 인증서를 발급합니다.

### 인증서 발급 확인

```bash
# Traefik 로그 확인
docker logs self-hosted-ai-starter-kit-traefik-1 -f | grep reflight
```

성공 메시지 예시:
```
[INFO] [reflight3d@docker] Server responded with a certificate
```

### 인증서 발급 실패 시

**원인 1**: DNS가 아직 전파되지 않음
→ 5-10분 대기 후 재시도

**원인 2**: 포트 80/443이 차단됨
→ 방화벽 및 포트 포워딩 확인

**원인 3**: 도메인 소유권 검증 실패
→ DNS A 레코드가 올바른 IP를 가리키는지 확인

---

## 트러블슈팅

### 1. "404 page not found" 오류

Traefik이 라우터를 인식하지 못함:

```bash
# 컨테이너 재시작
docker compose restart flight-viewer

# Traefik 재시작
docker restart self-hosted-ai-starter-kit-traefik-1
```

### 2. "Connection refused" 오류

포트가 열려있지 않음:

```bash
# 포트 확인
sudo netstat -tlnp | grep -E ':(80|443)\s'

# 방화벽 확인 (UFW 사용 시)
sudo ufw status
sudo ufw allow 80/tcp
sudo ufw allow 443/tcp
```

### 3. SSL 인증서 경고

아직 인증서가 발급되지 않았거나 자체 서명 인증서 사용 중:

```bash
# Let's Encrypt 인증서 발급 로그 확인
docker logs self-hosted-ai-starter-kit-traefik-1 2>&1 | grep -i acme | tail -20
```

---

## 대체 방법: IP 직접 접속

DNS 설정 없이 사용하려면:

### 포트 8084로 직접 접속 (HTTP만)

```
http://192.168.45.26:8084
```

**장점**: 즉시 사용 가능, DNS 불필요
**단점**: HTTPS 없음, 외부 접속 시 포트 포워딩 필요

---

## 최종 확인 체크리스트

- [ ] DNS A 레코드 추가: `reflight3d.flywithdata.com` → `192.168.45.26` (또는 외부 IP)
- [ ] DNS 전파 확인: `nslookup reflight3d.flywithdata.com`
- [ ] 포트 포워딩 (외부 접속 시): 80, 443 → `192.168.45.26`
- [ ] HTTPS 접속 테스트: `https://reflight3d.flywithdata.com`
- [ ] SSL 인증서 발급 확인: Traefik 로그
- [ ] 비행 데이터 로드: 3D 지구본 및 항공기 모델 표시

---

## 도움이 필요하면

```bash
# 전체 상태 확인 스크립트
cat > ~/check_reflight3d.sh << 'EOF'
#!/bin/bash

echo "====== Reflight3D 상태 확인 ======"
echo ""

echo "1. 컨테이너 상태:"
docker ps | grep reflight3d-viewer

echo ""
echo "2. 포트 8084 접속 테스트:"
curl -I http://localhost:8084 2>&1 | head -5

echo ""
echo "3. DNS 조회:"
nslookup reflight3d.flywithdata.com

echo ""
echo "4. Traefik 라우터 확인:"
docker inspect reflight3d-viewer | grep "traefik.http.routers" | head -3

echo ""
echo "5. Traefik 로그 (최근 10줄):"
docker logs self-hosted-ai-starter-kit-traefik-1 --tail=10 2>&1 | grep -v "predictive_qa"

echo ""
echo "====== 완료 ======"
EOF

chmod +x ~/check_reflight3d.sh
~/check_reflight3d.sh
```

이 스크립트를 실행하면 전체 상태를 한 번에 확인할 수 있습니다.
