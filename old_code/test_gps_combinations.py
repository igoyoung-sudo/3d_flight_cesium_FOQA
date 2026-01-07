import numpy as np

def get_bnr_value(frame, wpos, a1, sign=True):
    try:
        raw = frame[wpos - 1]
        if sign and raw >= 2048:
            raw -= 4096
        return raw * a1
    except IndexError:
        return 0.0

def detect_format(file_path):
    with open(file_path, 'rb') as f:
        sample = f.read(20000)
    for fmt in ['>u2', '<u2']:
        data = np.frombuffer(sample, dtype=fmt) & 0x0FFF
        if len(np.where(data == 0x247)[0]) > 1:
            return fmt
    return None

file_path = 'RE.DAT'
endian = detect_format(file_path)

with open(file_path, 'rb') as f:
    raw_data = np.fromfile(f, dtype=endian) & 0x0FFF

sync_indices = np.where(raw_data == 0x247)[0]

# 테스트할 조합들
combinations = [
    ('GPS1-A', 450, 405),  # Lat1(450) + Lon1(405)
    ('GPS1-B', 450, 641),  # Lat1(450) + Lon1(641)
    ('GPS1-C', 397, 405),  # Lat1(397) + Lon1(405)
    ('GPS1-D', 397, 641),  # Lat1(397) + Lon1(641)
    ('GPS2-A', 461, 469),  # Lat2(461) + Lon2(469)
    ('GPS2-B', 461, 472),  # Lat2(461) + Lon2(472)
    ('GPS2-C', 469, 472),  # Lat2(469) + Lon2(472)
]

TOULOUSE_LAT = 43.629
TOULOUSE_LON = 1.364

print('프레임 100 테스트 (툴루즈 공항 근처여야 함)')
print('='*80)
print(f'{"조합":>10s} {"위도":>10s} {"경도":>10s} {"평가":>30s}')
print('-'*80)

frame_idx = 100
start = sync_indices[frame_idx]
frame = raw_data[start : start + 1024]

for name, lat_word, lon_word in combinations:
    lat = get_bnr_value(frame, lat_word, 0.087890625, True)
    lon = get_bnr_value(frame, lon_word, 0.087890625, True)

    # 툴루즈 공항과의 거리 계산
    lat_diff = abs(lat - TOULOUSE_LAT)
    lon_diff = abs(lon - TOULOUSE_LON)

    if lat_diff < 1 and lon_diff < 1:
        evaluation = '✓ 툴루즈 공항 근처'
    elif -90 <= lat <= 90 and -180 <= lon <= 180:
        evaluation = '△ 유효 범위 내'
    else:
        evaluation = '✗ 범위 벗어남'

    print(f'{name:>10s} {lat:10.3f} {lon:10.3f} {evaluation:>30s}')

print('\n프레임 100-110 변화 확인 (가장 유력한 조합들)')
print('='*80)

# 가장 유력한 조합만 상세 확인
for name, lat_word, lon_word in [('GPS1-A', 450, 405), ('GPS2-B', 461, 472)]:
    print(f'\n{name}: Lat={lat_word}, Lon={lon_word}')
    print(f'{"Frame":>5s} {"위도":>10s} {"경도":>10s} {"고도(ft)":>10s}')
    print('-'*40)

    for i in range(100, 111):
        if i >= len(sync_indices):
            break
        start = sync_indices[i]
        frame = raw_data[start : start + 1024]

        lat = get_bnr_value(frame, lat_word, 0.087890625, True)
        lon = get_bnr_value(frame, lon_word, 0.087890625, True)
        alt = get_bnr_value(frame, 547, 64.0, True)

        # 유효한 데이터만 출력
        if -90 <= lat <= 90 and -180 <= lon <= 180:
            print(f'{i:5d} {lat:10.4f} {lon:10.4f} {alt:10.1f}')
