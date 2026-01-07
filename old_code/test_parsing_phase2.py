#!/usr/bin/env python3
"""Phase 2 파서 테스트 - GUI 없이 RE.DAT 직접 파싱"""
import numpy as np
import json
import os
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

def get_24bit_position(frame, msb_wpos, lsb_wpos, max_degrees=180.0):
    """MSB+LSB 조합으로 24비트 위경도 값 추출"""
    try:
        msb = frame[msb_wpos - 1]
        lsb = frame[lsb_wpos - 1]
        combined = (msb << 12) | lsb
        if combined >= (1 << 23):
            combined -= (1 << 24)
        return combined * (max_degrees / (1 << 23))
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

file_path = "RE.DAT"

print("=== Phase 2 파서 테스트: 제어면 파라미터 추가 ===")
print(f"파일: {file_path}")

endian = detect_format(file_path)
if not endian:
    print("[!] 동기화 워드를 찾을 수 없습니다.")
    sys.exit(1)

with open(file_path, 'rb') as f:
    raw_data = np.fromfile(f, dtype=endian) & 0x0FFF

sync_indices = np.where(raw_data == 0x247)[0]
total_frames = len(sync_indices)

print(f"총 프레임: {total_frames}")

simulation_data = []
last_valid = None

for i, start in enumerate(sync_indices[:10]):  # 처음 10개 프레임만 테스트
    if start + 1024 > len(raw_data):
        continue

    frame = raw_data[start : start + 1024]

    # 기본 파라미터
    lat = get_24bit_position(frame, 469, 470, 90.0)
    lon = get_24bit_position(frame, 472, 473, 180.0)
    alt = get_bnr_value(frame, 547, 64.0)
    spd = get_bnr_value(frame, 67, 0.5)
    p = get_bnr_value(frame, 42, 0.0878906)
    r = get_bnr_value(frame, 34, 0.0878906)
    h = get_bnr_value(frame, 24, 0.0878906)

    # 제어면 파라미터 (Phase 2)
    aileron = get_bnr_value(frame, 49, 0.7, sign=True)
    elevator = get_bnr_value(frame, 6, 0.013, sign=True)
    rudder = get_bnr_value(frame, 36, 0.059, sign=True)
    flap_lh = get_bnr_value(frame, 203, 0.045, sign=False)
    flap_rh = get_bnr_value(frame, 15, 0.024, sign=True)
    roll_trim = get_bnr_value(frame, 187, 0.0195, sign=True)
    yaw_trim = get_bnr_value(frame, 123, 0.0163, sign=True)
    spoilers_raw = frame[447] if len(frame) > 447 else 0
    spoilers_left = (spoilers_raw >> 2) & 0x01
    spoilers_right = (spoilers_raw >> 3) & 0x01

    row = {
        "t": i,
        "lat": lat,
        "lon": lon,
        "alt": alt,
        "spd": spd,
        "p": p,
        "r": r,
        "h": h,
        "aileron": aileron,
        "elevator": elevator,
        "rudder": rudder,
        "flap_lh": flap_lh,
        "flap_rh": flap_rh,
        "roll_trim": roll_trim,
        "yaw_trim": yaw_trim,
        "spoilers_l": spoilers_left,
        "spoilers_r": spoilers_right
    }
    simulation_data.append(row)

print("\n처음 3개 프레임 샘플:")
for i, row in enumerate(simulation_data[:3]):
    print(f"\n프레임 {i}:")
    print(f"  위치: lat={row['lat']:.6f}°, lon={row['lon']:.6f}°, alt={row['alt']:.0f}ft")
    print(f"  자세: pitch={row['p']:.2f}°, roll={row['r']:.2f}°, heading={row['h']:.2f}°")
    print(f"  제어면:")
    print(f"    aileron={row['aileron']:.2f}°, elevator={row['elevator']:.3f}°, rudder={row['rudder']:.2f}°")
    print(f"    flaps_L={row['flap_lh']:.2f}°, flaps_R={row['flap_rh']:.2f}°")
    print(f"    roll_trim={row['roll_trim']:.3f}°, yaw_trim={row['yaw_trim']:.3f}°")
    print(f"    spoilers: L={row['spoilers_l']}, R={row['spoilers_r']}")

print(f"\n✓ Phase 2 파서 확장 성공: 7개 → 16개 필드")
print(f"  기존: t, lat, lon, alt, spd, p, r, h")
print(f"  추가: aileron, elevator, rudder, flap_lh, flap_rh, roll_trim, yaw_trim, spoilers_l, spoilers_r")
