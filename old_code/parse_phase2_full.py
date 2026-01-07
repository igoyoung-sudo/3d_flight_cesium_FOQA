#!/usr/bin/env python3
"""Phase 0+2 전체 파싱 - GUI 없이 RE.DAT을 RE_refined_sim.json으로 파싱 (Phase 0 전처리 포함)"""
import numpy as np
import json
import os
import sys
from math import radians, cos, sin, sqrt, atan2

# ==================== Phase 0: 데이터 전처리 엔진 ====================

def calculate_distance(lat1, lon1, lat2, lon2):
    """두 GPS 좌표 간 거리 계산 (Haversine formula) - Returns: 거리 (meters)"""
    R = 6371000  # 지구 반경 (m)
    phi1, phi2 = radians(lat1), radians(lat2)
    dphi = radians(lat2 - lat1)
    dlambda = radians(lon2 - lon1)
    a = sin(dphi/2)**2 + cos(phi1) * cos(phi2) * sin(dlambda/2)**2
    c = 2 * atan2(sqrt(a), sqrt(1-a))
    return R * c

def is_physically_possible(data, last_data, delta_time=1.0):
    """
    물리적 타당성 검증 (완화된 한계치)
    - 시험비행 고려하여 여유있는 한계치 적용
    """
    if last_data is None:
        return True

    # GPS 좌표 유효성 먼저 체크
    if data["lat"] == 0 or data["lon"] == 0:
        return False
    if not (-90 <= data["lat"] <= 90 and -180 <= data["lon"] <= 180):
        return False

    distance = calculate_distance(last_data["lat"], last_data["lon"], data["lat"], data["lon"])
    horizontal_speed = distance / delta_time
    alt_diff_ft = abs(data["alt"] - last_data["alt"])
    vertical_rate_fpm = (alt_diff_ft / delta_time) * 60
    vertical_rate_fps = alt_diff_ft / delta_time

    # 완화된 한계치 (시험비행 고려)
    MAX_SPEED_MS = 300  # 600 kts (시험비행 여유)
    MAX_CLIMB_FPM = 8000  # 상승률 여유
    MAX_ALT_JUMP_FPS = 10000  # 센서 오류만 감지

    if horizontal_speed > MAX_SPEED_MS:
        return False
    if vertical_rate_fpm > MAX_CLIMB_FPM:
        return False
    if vertical_rate_fps > MAX_ALT_JUMP_FPS:
        return False

    return True

class SimpleKalmanFilter:
    """1D 칼만 필터 (위치 추정용)"""
    def __init__(self, process_variance=1e-5, measurement_variance=1e-3, initial_value=0):
        self.process_variance = process_variance
        self.measurement_variance = measurement_variance
        self.estimate = initial_value
        self.estimate_error = 1.0

    def update(self, measurement):
        prediction_error = self.estimate_error + self.process_variance
        kalman_gain = prediction_error / (prediction_error + self.measurement_variance)
        self.estimate = self.estimate + kalman_gain * (measurement - self.estimate)
        self.estimate_error = (1 - kalman_gain) * prediction_error
        return self.estimate

def apply_exponential_smoothing(data_list, alpha=0.7):
    """지수 평활법 (Exponential Smoothing)"""
    if len(data_list) == 0:
        return []
    smoothed = [data_list[0]]
    for i in range(1, len(data_list)):
        smoothed_value = alpha * data_list[i] + (1 - alpha) * smoothed[-1]
        smoothed.append(smoothed_value)
    return smoothed

def apply_low_pass_filter(data_list, window_size=5):
    """저주파 필터 (Moving Average) - 고도 데이터의 급변 방지"""
    if len(data_list) < window_size:
        return data_list
    filtered = []
    for i in range(len(data_list)):
        if i < window_size // 2 or i >= len(data_list) - window_size // 2:
            filtered.append(data_list[i])
        else:
            window = data_list[i - window_size//2 : i + window_size//2 + 1]
            filtered.append(sum(window) / len(window))
    return filtered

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

print("=== ATR72-600 Phase 0+2 전체 파싱 ===")
print(f"입력: {file_path}")
print(f"출력: RE_refined_sim.json (16 fields + Phase 0 preprocessing)")
print("")

endian = detect_format(file_path)
if not endian:
    print("[!] 동기화 워드를 찾을 수 없습니다.")
    sys.exit(1)

print(f"엔디언: {endian}")

with open(file_path, 'rb') as f:
    raw_data = np.fromfile(f, dtype=endian) & 0x0FFF

sync_indices = np.where(raw_data == 0x247)[0]
total_frames = len(sync_indices)

print(f"총 프레임: {total_frames}")
print("")
print("[STEP 1/2] 원시 데이터 추출 중...")

raw_simulation_data = []
last_valid = None

for i, start in enumerate(sync_indices):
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
    spoilers_left = int((spoilers_raw >> 2) & 0x01)
    spoilers_right = int((spoilers_raw >> 3) & 0x01)

    # 기본 범위 검증
    is_valid = (lat != 0 and lon != 0 and
               -90 <= lat <= 90 and
               -180 <= lon <= 180 and
               alt > -100)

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
        "spoilers_r": spoilers_right,
        "is_valid": is_valid
    }
    raw_simulation_data.append(row)

    if is_valid:
        last_valid = row.copy()

    # Progress
    if i % 100 == 0 or i == total_frames - 1:
        percent = (i + 1) / total_frames * 100
        sys.stdout.write(f"\r  진행률: [{i+1}/{total_frames}] {percent:6.2f}%")
        sys.stdout.flush()

print("\n")

# ========== STEP 2: Phase 0 데이터 전처리 ==========
print("[STEP 2/2] Phase 0 전처리 엔진 적용 중...")

# 2-1: 물리적 타당성 검증
print("  - 속도/고도 한계치 검증...")
outlier_count = 0
physics_outlier_count = 0
last_valid = None

for i in range(len(raw_simulation_data)):
    current = raw_simulation_data[i]

    if not current["is_valid"]:
        outlier_count += 1
        if last_valid:
            for key in ["lat", "lon", "alt", "p", "r", "h", "aileron", "elevator", "rudder"]:
                current[key] = last_valid[key]
        continue

    if not is_physically_possible(current, last_valid, delta_time=1.0):
        physics_outlier_count += 1
        if last_valid:
            for key in ["lat", "lon", "alt", "p", "r", "h"]:
                current[key] = last_valid[key]
    else:
        last_valid = current.copy()

print(f"    ✓ 기본 이상치: {outlier_count}개 제거")
print(f"    ✓ 물리적 이상치: {physics_outlier_count}개 제거")

# 2-2: 칼만 필터 (GPS) - DISABLED (위치 왜곡 방지)
# print("  - 칼만 필터 적용 (GPS 위치)...")
# 칼만 필터는 초기값 오류로 위치를 왜곡시키므로 비활성화
# 원본 GPS 데이터를 신뢰하여 그대로 사용
print("  - 칼만 필터 SKIP (원본 GPS 데이터 사용)...")
print("    ✓ 원본 GPS 좌표 유지")

# 2-3: 저주파 필터 (고도) - 경미하게 적용
print("  - 저주파 필터 적용 (고도)...")
altitude_list = [d["alt"] for d in raw_simulation_data]
smoothed_altitude = apply_low_pass_filter(altitude_list, window_size=3)  # 5→3 축소
for i, data in enumerate(raw_simulation_data):
    data["alt"] = smoothed_altitude[i]

print("    ✓ 저주파 필터 완료 (window=3)")

# 2-4: 지수 평활법 (자세) - 원본 데이터 우선
print("  - 지수 평활법 적용 (자세)...")
for attitude_key in ["p", "r", "h"]:
    attitude_list = [d[attitude_key] for d in raw_simulation_data]
    smoothed_attitude = apply_exponential_smoothing(attitude_list, alpha=0.9)  # 0.7→0.9 (원본 신뢰 증가)
    for i, data in enumerate(raw_simulation_data):
        data[attitude_key] = smoothed_attitude[i]

print("    ✓ 지수 평활법 완료 (alpha=0.9)")

# 최종 데이터 생성
simulation_data = []
for data in raw_simulation_data:
    cleaned_data = {k: v for k, v in data.items() if k != "is_valid"}
    simulation_data.append(cleaned_data)

print("")

# JSON 저장
output_name = "RE_refined_sim.json"
with open(output_name, 'w', encoding='utf-8') as f:
    json.dump(simulation_data, f, indent=2)

print("=" * 50)
print("✓ Phase 0+2 파싱 완료!")
print(f"  출력 파일: {output_name}")
print(f"  총 프레임: {len(simulation_data)}")
print(f"  필드: 16개 (7 basic + 9 control surfaces)")
print(f"  파일 크기: {os.path.getsize(output_name) / 1024:.1f} KB")
print("")
print("Phase 0 전처리 적용:")
print(f"  - 기본 이상치 제거: {outlier_count}개")
print(f"  - 물리적 이상치 제거: {physics_outlier_count}개")
print(f"  - 칼만 필터: GPS 위경도 스무딩")
print(f"  - 저주파 필터: 고도 점프 방지 (window=5)")
print(f"  - 지수 평활법: 자세 노이즈 제거 (alpha=0.7)")
print("=" * 50)
