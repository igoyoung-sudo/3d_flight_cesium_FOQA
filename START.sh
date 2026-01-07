#!/bin/bash

# ATR 72-600 Flight Visualization - 시작 스크립트
# reflight3d.flywithdata.com

echo "=========================================="
echo "  Reflight3D 시작"
echo "=========================================="
echo ""

# 현재 디렉토리 확인
if [ ! -f "docker-compose.yml" ]; then
    echo "❌ docker-compose.yml을 찾을 수 없습니다!"
    echo "   스크립트를 프로젝트 루트에서 실행하세요."
    exit 1
fi

# 필수 파일 확인
echo "📋 파일 확인 중..."

if [ ! -f "RE_refined_sim.json" ]; then
    echo "⚠️  경고: RE_refined_sim.json이 없습니다."
    echo "   parsing.py를 먼저 실행하여 데이터를 생성하세요."
fi

if [ ! -d "3d_model" ]; then
    echo "⚠️  경고: 3d_model 디렉토리가 없습니다."
    echo "   3D 모델이 없으면 점으로 표시됩니다."
fi

echo ""
echo "🐳 Docker 컨테이너 시작 중..."
docker-compose up -d --build

if [ $? -eq 0 ]; then
    echo ""
    echo "✅ 시작 완료!"
    echo ""
    echo "접속 방법:"
    echo "  - 직접 접속: http://$(hostname -I | awk '{print $1}'):8084"
    echo "  - 도메인 접속: https://reflight3d.flywithdata.com (Traefik 설정 필요)"
    echo ""
    echo "로그 확인:"
    echo "  docker-compose logs -f flight-viewer"
    echo ""
    echo "중지 방법:"
    echo "  docker-compose stop"
    echo ""
else
    echo ""
    echo "❌ 시작 실패!"
    echo "   로그를 확인하세요: docker-compose logs"
    exit 1
fi
