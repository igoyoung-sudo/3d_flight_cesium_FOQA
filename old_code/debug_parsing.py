import numpy as np
import json

def get_bnr_value(frame, wpos, a1, sign=True):
    """BNR 값 변환"""
    try:
        raw = frame[wpos - 1]
        if sign and raw >= 2048:
            raw -= 4096
        return raw * a1
    except IndexError:
        return 0.0

def detect_format(file_path):
    """엔디언 감지"""
    with open(file_path, 'rb') as f:
        sample = f.read(20000)
    for fmt in ['>u2', '<u2']:
        data = np.frombuffer(sample, dtype=fmt) & 0x0FFF
        if len(np.where(data == 0x247)[0]) > 1:
            return fmt
    return None

# RE.DAT 파일 읽기
file_path = 'RE.DAT'
endian = detect_format(file_path)

with open(file_path, 'rb') as f:
    raw_data = np.fromfile(f, dtype=endian) & 0x0FFF

sync_indices = np.where(raw_data == 0x247)[0]
print(f"총 프레임 수: {len(sync_indices)}")

# 첫 10개 프레임에서 여러 워드 위치 테스트
print("\n=== 프레임 100번 데이터 분석 ===")
frame_idx = 100
start = sync_indices[frame_idx]
frame = raw_data[start : start + 1024]

# 다양한 워드 위치에서 위경도 가능성 체크
test_positions = {
    'Lat_450': (450, 0.087890625),
    'Lon_461': (461, 0.087890625),
    'Lat_450_LSB': (451, 0.087890625/2048),  # LSB 가정
    'Lon_461_LSB': (462, 0.087890625/2048),
    # 다른 스케일 계수 테스트
    'Lat_450_alt1': (450, 180.0/2048),  # ±180도 범위
    'Lat_450_alt2': (450, 90.0/2048),   # ±90도 범위
}

print("\n워드 위치별 테스트:")
for name, (wpos, scale) in test_positions.items():
    val = get_bnr_value(frame, wpos, scale)
    raw_val = frame[wpos-1] if wpos <= len(frame) else 0
    print(f"{name:20s}: raw={raw_val:4d} (0x{raw_val:03X}) → {val:12.6f}°")

# MSB + LSB 조합 테스트
print("\n=== MSB+LSB 조합 테스트 ===")
lat_msb_raw = frame[449]  # word 450
lat_lsb_raw = frame[450]  # word 451
lon_msb_raw = frame[460]  # word 461
lon_lsb_raw = frame[461]  # word 462

# MSB가 상위 비트, LSB가 하위 비트인 경우
lat_combined = (lat_msb_raw << 12) | lat_lsb_raw
lon_combined = (lon_msb_raw << 12) | lon_lsb_raw

# 24비트 부호 있는 값으로 변환
if lat_combined >= (1 << 23):
    lat_combined -= (1 << 24)
if lon_combined >= (1 << 23):
    lon_combined -= (1 << 24)

# 24비트 스케일링 (2^24 = 16777216, 180/16777216 = 0.0000107...)
lat_24bit = lat_combined * (180.0 / (1 << 23))
lon_24bit = lon_combined * (180.0 / (1 << 23))

print(f"Lat MSB+LSB (24-bit): {lat_24bit:.6f}°")
print(f"Lon MSB+LSB (24-bit): {lon_24bit:.6f}°")

# 프레임 100~110의 데이터 확인
print("\n=== 프레임 100-110의 위경도 변화 ===")
for i in range(100, 111):
    if i >= len(sync_indices):
        break
    start = sync_indices[i]
    frame = raw_data[start : start + 1024]

    lat = get_bnr_value(frame, 450, 0.087890625)
    lon = get_bnr_value(frame, 461, 0.087890625)

    print(f"프레임 {i:3d}: lat={lat:8.4f}°, lon={lon:8.4f}°")
