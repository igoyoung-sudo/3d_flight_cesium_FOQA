import numpy as np
import json
import sys

def get_bnr_value(frame, wpos, a1, sign=True):
    """표 데이터에 기반한 BNR 물리량 변환 로직"""
    try:
        raw = frame[wpos - 1]
        if sign and raw >= 2048:
            raw -= 4096
        return raw * a1
    except IndexError:
        return 0.0

def detect_format(file_path):
    """엔디언(Endian) 감지"""
    with open(file_path, 'rb') as f:
        sample = f.read(20000)
    for fmt in ['>u2', '<u2']:
        data = np.frombuffer(sample, dtype=fmt) & 0x0FFF
        if len(np.where(data == 0x247)[0]) > 1:
            return fmt
    return None

# RE.DAT 파일 직접 지정
file_path = 'RE.DAT'
print(f"파일 파싱: {file_path}")

# 포맷 감지
endian = detect_format(file_path)
if not endian:
    print("[!] 오류: 동기화 워드를 찾을 수 없습니다.")
    sys.exit(1)

print(f"엔디언: {endian}")

# 파일 읽기
with open(file_path, 'rb') as f:
    raw_data = np.fromfile(f, dtype=endian) & 0x0FFF

sync_indices = np.where(raw_data == 0x247)[0]
total_frames = len(sync_indices)

print(f"총 프레임 수: {total_frames}")

simulation_data = []

# 파싱 루프
for i, start in enumerate(sync_indices):
    if start + 1024 > len(raw_data):
        continue

    frame = raw_data[start : start + 1024]

    # MOD 10470 / 07975 개조에 따른 워드 위치(Wpos) 적용
    # Word positions verified against actual data testing
    # GPS2 사용 (GPS1과 GPS2를 섞으면 안됨!)
    row = {
        "t": i,
        "lat": get_bnr_value(frame, 469, 0.087890625),    # Latitude 2 MSB (GPS2) - CORRECTED
        "lon": get_bnr_value(frame, 472, 0.087890625),    # Longitude 2 MSB (GPS2)
        "alt": get_bnr_value(frame, 547, 64.0),           # Press Alt 1 gross (MOD 7975)
        "spd": get_bnr_value(frame, 67, 0.5),             # Computed Airspeed MSB (knots)
        "p": get_bnr_value(frame, 42, 0.0878906),         # Pitch Attitude 1 (MOD 10470)
        "r": get_bnr_value(frame, 34, 0.0878906),         # Roll Attitude 1 (MOD 10470)
        "h": get_bnr_value(frame, 24, 0.0878906)          # Magnetic Heading 1 (MOD 10470)
    }
    simulation_data.append(row)

    if i % 100 == 0:
        sys.stdout.write(f"\r진행률: {i}/{total_frames} ({100*i/total_frames:.1f}%)")
        sys.stdout.flush()

print(f"\n완료: {len(simulation_data)} 프레임")

# JSON 저장
output_name = "RE_sim.json"
with open(output_name, 'w', encoding='utf-8') as f:
    json.dump(simulation_data, f, indent=2)

print(f"저장 완료: {output_name}")

# 통계 출력
lats = [d['lat'] for d in simulation_data]
lons = [d['lon'] for d in simulation_data]
alts = [d['alt'] for d in simulation_data]

valid = [(lat, lon, alt) for lat, lon, alt in zip(lats, lons, alts)
         if -90 <= lat <= 90 and -180 <= lon <= 180 and alt > -500]

print(f"\n통계:")
print(f"  위도: {min(lats):.4f}° ~ {max(lats):.4f}°")
print(f"  경도: {min(lons):.4f}° ~ {max(lons):.4f}°")
print(f"  고도: {min(alts):.0f} ~ {max(alts):.0f} ft")
print(f"  유효 데이터: {len(valid)}/{len(simulation_data)} ({100*len(valid)/len(simulation_data):.1f}%)")
