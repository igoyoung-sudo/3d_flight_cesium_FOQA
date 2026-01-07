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

# RE.DAT 파일 읽기
file_path = 'RE.DAT'
endian = detect_format(file_path)

with open(file_path, 'rb') as f:
    raw_data = np.fromfile(f, dtype=endian) & 0x0FFF

sync_indices = np.where(raw_data == 0x247)[0]
print(f"총 프레임 수: {len(sync_indices)}\n")

# 프레임 100번으로 테스트
frame_idx = 100
start = sync_indices[frame_idx]
frame = raw_data[start : start + 1024]

print("="*80)
print(f"프레임 {frame_idx} 테스트")
print("="*80)

# 문서에 따른 파라미터 위치 테스트
test_configs = [
    ('Latitude 1 MSB (Doc: 397)', 397, 0.0878906, True),
    ('Latitude 2 MSB (Doc: 461)', 461, 0.0878906, True),
    ('Latitude (Current: 450)', 450, 0.087890625, True),
    None,  # 빈 줄
    ('Longitude 1 MSB (Doc: 405)', 405, 0.087890625, True),
    ('Longitude 1 MSB (Doc: 641)', 641, 0.087890625, True),
    ('Longitude 2 MSB (Doc: 469)', 469, 0.087890625, True),
    ('Longitude 2 MSB (Doc: 472)', 472, 0.087890625, True),
    ('Longitude (Current: 461)', 461, 0.087890625, True),
    None,
    ('Pitch (Doc: 137)', 137, 0.0878906, True),
    ('Pitch (Current: 42)', 42, 0.0878906, True),
    None,
    ('Roll (Doc: 192)', 192, 0.0878906, True),
    ('Roll (Current: 34)', 34, 0.0878906, True),
    None,
    ('Heading (Doc: 29)', 29, 0.0878906, True),
    ('Heading (Current: 24)', 24, 0.0878906, True),
    None,
    ('Alt (Doc: 546)', 546, 64.0, True),
    ('Alt (Current: 547)', 547, 64.0, True),
]

for config in test_configs:
    if config is None:  # 빈 줄
        print()
        continue

    name, wpos, scale, sign = config
    val = get_bnr_value(frame, wpos, scale, sign)
    raw = frame[wpos-1]
    print(f"{name:35s}: raw={raw:4d} (0x{raw:03X}) → {val:12.6f}")

# 여러 프레임에서 변화 확인
print("\n" + "="*80)
print("프레임 100-120의 변화 확인 (현재 vs 문서)")
print("="*80)
print(f"{'Frame':>5s} | {'Lat(450)':>10s} {'Lat(461)':>10s} {'Lat(397)':>10s} | {'Lon(461)':>10s} {'Lon(469)':>10s} {'Lon(472)':>10s}")
print("-"*80)

for i in range(100, 121):
    if i >= len(sync_indices):
        break
    start = sync_indices[i]
    frame = raw_data[start : start + 1024]

    lat_450 = get_bnr_value(frame, 450, 0.087890625, True)
    lat_461 = get_bnr_value(frame, 461, 0.0878906, True)
    lat_397 = get_bnr_value(frame, 397, 0.0878906, True)

    lon_461 = get_bnr_value(frame, 461, 0.087890625, True)
    lon_469 = get_bnr_value(frame, 469, 0.087890625, True)
    lon_472 = get_bnr_value(frame, 472, 0.087890625, True)

    print(f"{i:5d} | {lat_450:10.4f} {lat_461:10.4f} {lat_397:10.4f} | {lon_461:10.4f} {lon_469:10.4f} {lon_472:10.4f}")
