# Dockerfile for ATR 72-600 Flight Data Visualization
FROM nginx:alpine

# 작업 디렉토리 생성
WORKDIR /usr/share/nginx/html

# 애플리케이션 파일 복사
COPY cesium_view.html index.html
COPY csv_viewer.html /usr/share/nginx/html/csv_viewer.html
COPY chart_analysis.html /usr/share/nginx/html/chart_analysis.html
COPY parsing.py /app/parsing.py
COPY 3d_model/ /usr/share/nginx/html/3d_model/

# JSON 데이터 파일 복사 (초기 빌드용, 실행 시 볼륨으로 덮어씌워짐)
COPY RE_refined_sim.json /usr/share/nginx/html/RE_refined_sim.json

# Unified Parser로 생성된 최종 파일들 (MSB+LSB Combined)
COPY Flight_RE_Combined_cesium.json /usr/share/nginx/html/
COPY Flight_RE_Combined_chart.json /usr/share/nginx/html/
COPY Flight_RE_Combined_meta.json /usr/share/nginx/html/

COPY HL5264_REC00019_cesium.json /usr/share/nginx/html/
COPY HL5264_REC00019_chart.json /usr/share/nginx/html/
COPY HL5264_REC00019_meta.json /usr/share/nginx/html/

COPY HL5264_REC00020_cesium.json /usr/share/nginx/html/
COPY HL5264_REC00020_chart.json /usr/share/nginx/html/
COPY HL5264_REC00020_meta.json /usr/share/nginx/html/

# Nginx 설정 (CORS 허용 및 대용량 파일 지원)
RUN echo 'server {' > /etc/nginx/conf.d/default.conf && \
    echo '    listen 80;' >> /etc/nginx/conf.d/default.conf && \
    echo '    server_name reflight3d.flywithdata.com;' >> /etc/nginx/conf.d/default.conf && \
    echo '    root /usr/share/nginx/html;' >> /etc/nginx/conf.d/default.conf && \
    echo '    index index.html;' >> /etc/nginx/conf.d/default.conf && \
    echo '' >> /etc/nginx/conf.d/default.conf && \
    echo '    # CORS 헤더' >> /etc/nginx/conf.d/default.conf && \
    echo '    add_header Access-Control-Allow-Origin *;' >> /etc/nginx/conf.d/default.conf && \
    echo '    add_header Access-Control-Allow-Methods "GET, POST, OPTIONS";' >> /etc/nginx/conf.d/default.conf && \
    echo '' >> /etc/nginx/conf.d/default.conf && \
    echo '    # 대용량 파일 지원' >> /etc/nginx/conf.d/default.conf && \
    echo '    client_max_body_size 100M;' >> /etc/nginx/conf.d/default.conf && \
    echo '' >> /etc/nginx/conf.d/default.conf && \
    echo '    # Gzip 압축' >> /etc/nginx/conf.d/default.conf && \
    echo '    gzip on;' >> /etc/nginx/conf.d/default.conf && \
    echo '    gzip_types application/json application/javascript text/css text/html;' >> /etc/nginx/conf.d/default.conf && \
    echo '' >> /etc/nginx/conf.d/default.conf && \
    echo '    location / {' >> /etc/nginx/conf.d/default.conf && \
    echo '        try_files $uri $uri/ =404;' >> /etc/nginx/conf.d/default.conf && \
    echo '    }' >> /etc/nginx/conf.d/default.conf && \
    echo '' >> /etc/nginx/conf.d/default.conf && \
    echo '    # JSON 파일 MIME 타입 설정' >> /etc/nginx/conf.d/default.conf && \
    echo '    location ~* \.json$ {' >> /etc/nginx/conf.d/default.conf && \
    echo '        add_header Content-Type application/json;' >> /etc/nginx/conf.d/default.conf && \
    echo '    }' >> /etc/nginx/conf.d/default.conf && \
    echo '}' >> /etc/nginx/conf.d/default.conf

EXPOSE 80

CMD ["nginx", "-g", "daemon off;"]
